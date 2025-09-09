from fastapi import APIRouter
from pathlib import Path
from ...services.queue_service import queue_service
from ...services.streaming_service import render_audio_to_video, STREAM_DIR
from ...services.streaming_service import package_to_hls
from ...services.playout_service import playout_service
from ...services.playout_service import playout_service


router = APIRouter()


@router.get("/hls-status")
async def hls_status() -> dict[str, str | bool]:
    root = Path("media/streams")
    manifest = root / "stream.m3u8"
    return {
        "hls_present": manifest.exists(),
        "manifest": "/streams/stream.m3u8" if manifest.exists() else "",
        "message": "ready" if manifest.exists() else "not generated",
    }


@router.post("/start")
async def start_stream() -> dict[str, str | int | bool]:
    await playout_service.start()
    return {"started": True, "message": "playout started", "manifest": "/streams/stream.m3u8"}


@router.get("/current")
async def current_track() -> dict:
    track = queue_service.current_track
    if not track:
        return {}
    return {
        "id": track.id,
        "title": track.title,
        "artist": track.artist,
        "duration": track.duration,
        "platform": track.platform,
        "thumbnail_url": getattr(track, "thumbnail_url", ""),
        "tags": track.tags or [],
        "play_count": track.play_count,
        "submitted_by": track.submitted_by,
        "submitter_username": getattr(track.submitter, "username", "")
    }


@router.post("/stop")
async def stop_stream() -> dict[str, bool]:
    await playout_service.stop()
    return {"stopped": True}


@router.post("/start-loop")
async def start_loop() -> dict:
    await playout_service.start()
    return {"running": True}


@router.post("/stop")
async def stop_loop() -> dict:
    await playout_service.stop()
    return {"running": False}


@router.get("/status")
async def status() -> dict:
    base = await hls_status()
    loop = playout_service.status()
    return {**base, **loop}


