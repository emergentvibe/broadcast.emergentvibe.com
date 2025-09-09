import asyncio
import logging
from pathlib import Path
from typing import Optional

from .queue_service import queue_service
from .streaming_service import render_audio_to_video, package_to_hls, STREAM_DIR


logger = logging.getLogger(__name__)


class PlayoutService:
    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._running: bool = False

    def is_running(self) -> bool:
        return self._running and self._task is not None and not self._task.done()

    async def start(self) -> bool:
        if self.is_running():
            return False
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        return True

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except Exception:
                pass
            self._task = None

    async def _run_loop(self) -> None:
        # Simple sequential playout
        while self._running:
            try:
                # Ensure next track
                next_track = await queue_service.get_next_track()
                if not next_track:
                    await queue_service.update_current_queue()
                    await asyncio.sleep(2)
                    continue

                # Determine media source; render audio-only to video
                input_path = next_track.file_path
                video_exts = (".mp4", ".mov", ".webm", ".mkv")
                if not input_path.lower().endswith(video_exts):
                    output_video = str(STREAM_DIR / f"track_{next_track.id}.mp4")
                    render_audio_to_video(
                        audio_path=input_path,
                        output_video_path=output_video,
                        background_image_url=getattr(next_track, "thumbnail_url", None),
                        title=getattr(next_track, "title", None),
                        artist=getattr(next_track, "artist", None),
                        track_id=getattr(next_track, "id", None),
                    )
                    source = output_video
                else:
                    source = input_path

                # Set current and package to HLS. Blocking call in thread.
                queue_service.current_track = next_track
                await asyncio.to_thread(package_to_hls, source, str(STREAM_DIR))

                # Mark played and continue
                await queue_service.mark_track_played(next_track)
            except asyncio.CancelledError:
                logger.info("Playout loop cancelled")
                break
            except Exception as e:
                logger.exception("Playout loop error: %s", e)
                # Small backoff to avoid tight error loop
                await asyncio.sleep(1)


playout_service = PlayoutService()

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Optional

from ..core.config import settings
from ..core.database import AsyncSessionLocal
from sqlalchemy import select
from ..models.state import PlayoutState
from ..models.track import Track
from .queue_service import queue_service
from .streaming_service import (
    STREAM_DIR,
    render_audio_to_video,
    package_to_hls,
    start_keepalive_hls,
)


VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".mkv")
TEMP_RENDER_DIR = Path("media/tmp")


def clear_hls_segments() -> None:
    Path(STREAM_DIR).mkdir(parents=True, exist_ok=True)
    for item in Path(STREAM_DIR).glob("*"):
        try:
            os.remove(item)
        except Exception:
            # Best-effort cleanup
            pass


class PlayoutService:
    def __init__(self) -> None:
        self._is_running: bool = False
        self._task: Optional[asyncio.Task] = None
        self._stop_event: asyncio.Event = asyncio.Event()
        self._replenish_task: Optional[asyncio.Task] = None
        self._min_queue_length: int = 10
        self._ffmpeg_proc: Optional[subprocess.Popen] = None
        self._prerender_task: Optional[asyncio.Task] = None
        self._prerender_cache: dict[int, str] = {}
        self._keepalive_proc: Optional[subprocess.Popen] = None

    async def start(self) -> None:
        if self._is_running:
            return
        self._is_running = True
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop())
        self._replenish_task = asyncio.create_task(self._replenish_loop())

    async def stop(self) -> None:
        if not self._is_running:
            return
        self._stop_event.set()
        # Try to stop ffmpeg if running
        if self._ffmpeg_proc and self._ffmpeg_proc.poll() is None:
            try:
                self._ffmpeg_proc.terminate()
            except Exception:
                pass
        # Cancel prerender if running
        if self._prerender_task and not self._prerender_task.done():
            try:
                self._prerender_task.cancel()
            except Exception:
                pass
        if self._task:
            try:
                await self._task
            finally:
                self._task = None
        if self._replenish_task:
            try:
                await self._replenish_task
            finally:
                self._replenish_task = None
        if self._keepalive_proc and self._keepalive_proc.poll() is None:
            try:
                self._keepalive_proc.terminate()
            except Exception:
                pass
        self._is_running = False

    async def skip_current(self) -> None:
        """Terminate the current ffmpeg process to trigger immediate rotation to next track."""
        # If an ffmpeg process is running, terminate it; the main loop will detect exit and rotate
        if self._ffmpeg_proc and self._ffmpeg_proc.poll() is None:
            try:
                self._ffmpeg_proc.terminate()
            except Exception:
                pass

    def status(self) -> dict:
        track = queue_service.current_track
        return {
            "running": self._is_running,
            "current_track_id": getattr(track, "id", None),
            "current_title": getattr(track, "title", None),
        }

    async def _run_loop(self) -> None:
        # Attempt recovery of last known track; if exists, treat as finished and rotate
        try:
            recovered = await self._recover_state()
            if recovered:
                queue_service.current_track = recovered
        except Exception:
            pass

        while not self._stop_event.is_set():
            try:
                # Ensure there is something in the queue
                if not queue_service.current_queue:
                    await queue_service.update_current_queue()

                # Pick next track
                next_track = await queue_service.get_next_track()
                if not next_track:
                    # No track available: ensure keepalive HLS is running
                    if (not self._ffmpeg_proc or self._ffmpeg_proc.poll() is not None) and (
                        not self._keepalive_proc or self._keepalive_proc.poll() is not None
                    ):
                        try:
                            self._keepalive_proc = start_keepalive_hls(str(STREAM_DIR))
                        except Exception:
                            pass
                    try:
                        await asyncio.wait_for(self._stop_event.wait(), timeout=2.0)
                    except asyncio.TimeoutError:
                        pass
                    continue

                # Determine source (render if audio only)
                input_path = next_track.file_path
                source_path: str
                temp_render_path: Optional[str] = None

                # Skip if file missing
                if not input_path or not os.path.exists(input_path):
                    continue

                # Use prerendered if available
                cached = self._prerender_cache.pop(next_track.id, None)
                if cached and os.path.exists(cached):
                    temp_render_path = cached
                    source_path = temp_render_path
                elif not input_path.lower().endswith(VIDEO_EXTENSIONS):
                    TEMP_RENDER_DIR.mkdir(parents=True, exist_ok=True)
                    temp_render_path = str(TEMP_RENDER_DIR / f"track_{next_track.id}.mp4")
                    # Synchronous render for current item
                    render_audio_to_video(
                        audio_path=input_path,
                        output_video_path=temp_render_path,
                        background_image_url=getattr(next_track, "thumbnail_url", None),
                        title=getattr(next_track, "title", None),
                        artist=getattr(next_track, "artist", None),
                        track_id=getattr(next_track, "id", None),
                    )
                    source_path = temp_render_path
                else:
                    source_path = input_path

                # Rotate HLS output and start packaging
                queue_service.current_track = next_track
                await self._persist_state(next_track.id)
                # If keepalive is running, stop it before starting real track
                if self._keepalive_proc and self._keepalive_proc.poll() is None:
                    try:
                        self._keepalive_proc.terminate()
                    except Exception:
                        pass
                    self._keepalive_proc = None
                # Do not clear segments between tracks; keep manifest continuous
                # If an ffmpeg process is still running from previous item, stop it before starting new one
                if self._ffmpeg_proc and self._ffmpeg_proc.poll() is None:
                    try:
                        self._ffmpeg_proc.terminate()
                        await asyncio.sleep(0.3)
                        if self._ffmpeg_proc.poll() is None:
                            self._ffmpeg_proc.kill()
                    except Exception:
                        pass
                self._ffmpeg_proc = package_to_hls(source_path, str(STREAM_DIR))

                # Start prerender for the following item (best-effort)
                await self._maybe_start_prerender()

                # Sleep roughly for track duration (bounded) before rotating
                duration = float(next_track.duration or 0)
                if duration <= 0:
                    duration = 180.0
                duration = min(duration + 2.0, float(settings.max_duration_seconds))

                await self._wait_with_checks(duration)

                # Mark played and cleanup temp
                await queue_service.mark_track_played(next_track)
                await self._persist_state(None)
                # Leave ffmpeg running; the next rotation will start a new process after checking
                if temp_render_path and os.path.exists(temp_render_path):
                    try:
                        os.remove(temp_render_path)
                    except Exception:
                        pass

            except Exception:
                # On any failure, small backoff then continue to next
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=2.0)
                except asyncio.TimeoutError:
                    pass

        # If we exited the loop naturally (e.g., queue empty), start a keepalive HLS to prevent stream ending
        if not self._stop_event.is_set():
            try:
                self._keepalive_proc = start_keepalive_hls(str(STREAM_DIR))
            except Exception:
                pass

    async def _maybe_start_prerender(self) -> None:
        # If a prerender is running, do nothing
        if self._prerender_task and not self._prerender_task.done():
            return
        if not queue_service.current_queue:
            return
        candidate = queue_service.current_queue[0]
        if candidate.file_path.lower().endswith(VIDEO_EXTENSIONS):
            return
        TEMP_RENDER_DIR.mkdir(parents=True, exist_ok=True)
        target = str(TEMP_RENDER_DIR / f"track_{candidate.id}.mp4")
        if os.path.exists(target):
            self._prerender_cache[candidate.id] = target
            return

        async def _run() -> None:
            loop = asyncio.get_event_loop()
            try:
                await loop.run_in_executor(
                    None,
                    lambda: render_audio_to_video(
                        audio_path=candidate.file_path,
                        output_video_path=target,
                        background_image_url=getattr(candidate, "thumbnail_url", None),
                        title=getattr(candidate, "title", None),
                        artist=getattr(candidate, "artist", None),
                        track_id=getattr(candidate, "id", None),
                    ),
                )
                self._prerender_cache[candidate.id] = target
            except Exception:
                # Best-effort; skip on error
                pass

        self._prerender_task = asyncio.create_task(_run())

    async def _wait_with_checks(self, timeout: float) -> None:
        tick = 1.0
        elapsed = 0.0
        while elapsed < timeout:
            if self._stop_event.is_set():
                return
            # If ffmpeg exited early, return to rotate
            if self._ffmpeg_proc and self._ffmpeg_proc.poll() is not None:
                return
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=tick)
            except asyncio.TimeoutError:
                pass
            elapsed += tick

    async def _persist_state(self, current_track_id: Optional[int]) -> None:
        async with AsyncSessionLocal() as session:
            # Ensure single row exists
            stmt = select(PlayoutState).limit(1)
            result = await session.execute(stmt)
            state: Optional[PlayoutState] = result.scalar_one_or_none()
            if not state:
                state = PlayoutState(id=1)
                session.add(state)
            state.current_track_id = current_track_id
            await session.commit()

    async def _recover_state(self) -> Optional[Track]:
        async with AsyncSessionLocal() as session:
            stmt = select(PlayoutState).limit(1)
            result = await session.execute(stmt)
            state: Optional[PlayoutState] = result.scalar_one_or_none()
            if state and state.current_track_id:
                tstmt = select(Track).where(Track.id == state.current_track_id)
                tresult = await session.execute(tstmt)
                return tresult.scalar_one_or_none()
            return None

    async def _replenish_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                # Maintain a minimum queue length by topping up
                current_len = len(queue_service.current_queue)
                if current_len < self._min_queue_length:
                    need = self._min_queue_length - current_len
                    # Generate 'need' items and append
                    additions = await queue_service.generate_queue(size=need)
                    if additions:
                        queue_service.current_queue.extend(additions)
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    pass
            except Exception:
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=2.0)
                except asyncio.TimeoutError:
                    pass


# Global instance
playout_service = PlayoutService()


