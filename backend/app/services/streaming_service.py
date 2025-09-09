from pathlib import Path
import subprocess
import re
from typing import Optional
import httpx
import os
from ..core.config import settings


STREAM_DIR = Path("media/streams")


def ensure_stream_dir() -> None:
    STREAM_DIR.mkdir(parents=True, exist_ok=True)


def package_to_hls(input_path: str, output_dir: str | None = None) -> subprocess.Popen:
    ensure_stream_dir()
    out_dir = Path(output_dir) if output_dir else STREAM_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-y",
        "-re",
        "-i",
        input_path,
        # Align GOP/keyframes to segment boundaries (30fps * 4s = 120)
        "-g", "120",
        "-keyint_min", "120",
        "-sc_threshold", "0",
        "-force_key_frames", "expr:gte(t,n_forced*4)",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-f",
        "hls",
        "-hls_time",
        "4",
        "-hls_list_size",
        "15",
        "-hls_flags",
        "append_list+delete_segments+omit_endlist+independent_segments",
        str(out_dir / "stream.m3u8"),
    ]
    proc = subprocess.Popen(cmd)
    return proc


def _safe_text(text: str) -> str:
    # Escape characters for drawtext
    if text is None:
        return ""
    t = text.replace(':', '\\:')
    t = t.replace("'", "\\'")
    return t


def _download_image(url: str, track_id: Optional[int]) -> Optional[str]:
    if not url or not url.startswith("http"):
        return None
    out_dir = Path("media/branding/thumbs")
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = f"thumb_{track_id}.jpg" if track_id is not None else "thumb_temp.jpg"
    out_path = out_dir / fname
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url)
            if resp.status_code == 200 and resp.content:
                out_path.write_bytes(resp.content)
                return str(out_path)
    except Exception:
        return None
    return None


def render_audio_to_video(
    audio_path: str,
    output_video_path: str,
    slate_image_path: Optional[str] = None,
    background_image_url: Optional[str] = None,
    title: Optional[str] = None,
    artist: Optional[str] = None,
    track_id: Optional[int] = None,
) -> None:
    """Render an audio file into MP4 showing the cover/thumbnail above the title.
    - If background_image_url provided, download and use it as the cover image.
    - Otherwise, fall back to the default slate as the cover image.
    - Layout: black background 1920x1080, cover centered near top, title/artist below.
    """
    slate = slate_image_path or settings.branding_slate_path
    Path(output_video_path).parent.mkdir(parents=True, exist_ok=True)

    # Prefer local file for cover to avoid remote fetch issues
    cover_path = _download_image(background_image_url, track_id) if background_image_url else None
    if not cover_path:
        cover_path = slate

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    has_font = os.path.exists(font_path)
    text_title = _safe_text(title or "")
    text_artist = _safe_text(artist or "")

    # Build filter: cover scaled to fit within 1920x820, placed at y=120; optional text below
    if has_font and (text_title or text_artist):
        filter_complex = (
            f"[0:v]scale=1920:820:force_original_aspect_ratio=decrease[cov];"
            f"[1:v][cov]overlay=(W-w)/2:120[tmp];"
            f"[tmp]drawtext=fontfile='{font_path}':text='{text_title}':fontsize=54:fontcolor=white:x=(w-text_w)/2:y=960,"
            f"drawtext=fontfile='{font_path}':text='{text_artist}':fontsize=40:fontcolor=white@0.9:x=(w-text_w)/2:y=1016[v]"
        )
    else:
        filter_complex = (
            f"[0:v]scale=1920:820:force_original_aspect_ratio=decrease[cov];"
            f"[1:v][cov]overlay=(W-w)/2:120[v]"
        )

    cmd = [
        "ffmpeg","-y",
        "-loop","1","-framerate","30","-i", cover_path,   # 0: cover image (looped)
        "-f","lavfi","-i","color=c=black:s=1920x1080:r=30",  # 1: black bg
        "-i", audio_path,                                      # 2: audio
        "-filter_complex", filter_complex,
        "-map","[v]","-map","2:a",
        "-c:v","libx264","-preset","veryfast","-tune","stillimage","-pix_fmt","yuv420p",
        "-af","loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:a","aac","-b:a","160k","-shortest", output_video_path
    ]

    subprocess.check_call(cmd)


def start_keepalive_hls(output_dir: str | None = None) -> subprocess.Popen:
    """Start an infinite silent keepalive HLS stream (black background + silence)."""
    ensure_stream_dir()
    out_dir = Path(output_dir) if output_dir else STREAM_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-y",
        "-re",
        "-f", "lavfi", "-i", "color=c=black:s=1920x1080:r=30",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-g", "120",
        "-keyint_min", "120",
        "-sc_threshold", "0",
        "-force_key_frames", "expr:gte(t,n_forced*4)",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-tune", "stillimage",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "160k",
        "-f", "hls",
        "-hls_time", "4",
        "-hls_list_size", "15",
        "-hls_flags", "append_list+delete_segments+omit_endlist+independent_segments",
        str(out_dir / "stream.m3u8"),
    ]
    return subprocess.Popen(cmd)

