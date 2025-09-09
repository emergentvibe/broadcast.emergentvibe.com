import os
import pytest
from httpx import AsyncClient
from fastapi import status

from app.main import app


@pytest.mark.asyncio
async def test_health_ok():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.get("/health")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_random_next_no_tracks_returns_null(monkeypatch):
    # Ensure queue is empty and no tracks exist by mocking service generate_queue
    from app.services import queue_service as qs_mod

    async def fake_generate_queue(size: int | None = None):
        return []

    monkeypatch.setattr(qs_mod.queue_service, "generate_queue", fake_generate_queue)

    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/api/v1/tracks/queue/random-next")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["queued_track_id"] is None



