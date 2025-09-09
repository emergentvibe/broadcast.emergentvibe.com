import pytest
from httpx import AsyncClient
from fastapi import status

from app.main import app


@pytest.mark.asyncio
async def test_stream_start_no_tracks(monkeypatch):
    # Force queue to return no tracks
    from app.services import queue_service as qs_mod

    async def fake_get_next_track():
        return None

    monkeypatch.setattr(qs_mod.queue_service, "get_next_track", fake_get_next_track)

    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/api/v1/stream/start")
    assert resp.status_code == status.HTTP_200_OK
    body = resp.json()
    assert body.get("started") == False


@pytest.mark.asyncio
async def test_stream_start_audio_renders_and_packages(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from app.api.routes import stream as stream_routes
    from app.services import queue_service as qs_mod

    fake_track = SimpleNamespace(id=999, file_path="/tmp/fake.mp3")

    async def fake_get_next_track():
        return fake_track

    called = {"render": False, "package": False}

    def fake_render(audio_path: str, output_video_path: str, slate_image_path: str | None = None):
        called["render"] = True

    def fake_package(input_path: str, output_dir: str | None = None):
        called["package"] = True

    monkeypatch.setattr(qs_mod.queue_service, "get_next_track", fake_get_next_track)
    # Patch the symbols used by the route module
    monkeypatch.setattr(stream_routes, "render_audio_to_video", fake_render)
    monkeypatch.setattr(stream_routes, "package_to_hls", fake_package)

    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/api/v1/stream/start")

    assert resp.status_code == status.HTTP_200_OK
    assert resp.json().get("started") == True
    assert called["render"] is True
    assert called["package"] is True


