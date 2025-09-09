import pytest
from httpx import AsyncClient
from fastapi import status

from app.main import app


@pytest.mark.asyncio
async def test_submit_track_validation():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        # Missing auth should fail because endpoint expects bearer token now
        resp = await ac.post("/api/v1/tracks/submit", json={"url": "https://example.com"})
    assert resp.status_code in (status.HTTP_400_BAD_REQUEST, status.HTTP_401_UNAUTHORIZED)


@pytest.mark.asyncio
async def test_queue_random_next_endpoint_exists(monkeypatch):
    # Avoid DB access by stubbing queue generate
    from app.services import queue_service as qs_mod
    async def fake_generate_queue(size: int | None = None):
        return []
    monkeypatch.setattr(qs_mod.queue_service, "generate_queue", fake_generate_queue)
    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/api/v1/tracks/queue/random-next")
    assert resp.status_code == status.HTTP_200_OK
    assert "queued_track_id" in resp.json()


