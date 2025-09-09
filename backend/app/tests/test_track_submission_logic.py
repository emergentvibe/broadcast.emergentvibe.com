import pytest
from httpx import AsyncClient
from fastapi import status

from app.main import app
from app.core.database import SessionLocal
from app.models.user import User
from app.core.auth import get_current_user
from app.core.database import get_db, Base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker


test_engine = None
TestSessionLocal = None


async def override_db_dep():
    # Shared in-memory SQLite for the duration of the test session
    global test_engine, TestSessionLocal
    if test_engine is None:
        test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    async with TestSessionLocal() as session:
        yield session


async def _ensure_user(username: str = "tester", email: str = "tester@example.com") -> User:
    # Ensure test engine/session are initialized
    global test_engine, TestSessionLocal
    if test_engine is None:
        test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    from sqlalchemy import select
    async with TestSessionLocal() as db:
        existing = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
        if existing:
            return existing
        u = User(username=username, email=email)
        db.add(u)
        await db.commit()
        await db.refresh(u)
        return u


@pytest.mark.asyncio
async def test_submit_track_success_and_duplicate(monkeypatch):
    user = await _ensure_user()

    # Override auth dependency to return our user
    async def fake_current_user():
        return user

    app.dependency_overrides[get_current_user] = fake_current_user
    app.dependency_overrides[get_db] = override_db_dep

    # Stub download service to avoid network/ffmpeg
    from app.api.routes import tracks as tracks_routes

    async def fake_extract_metadata(url: str):
        return {
            "title": "Test Title",
            "artist": "Test Artist",
            "duration": 120,
            "platform": "youtube",
            "tags": ["test"],
            "description": "desc",
            "thumbnail_url": "",
        }

    async def fake_download_audio(url: str, track_id: int) -> str:
        return "/tmp/fake.mp3"

    monkeypatch.setattr(tracks_routes.download_service, "extract_metadata", fake_extract_metadata)
    monkeypatch.setattr(tracks_routes.download_service, "download_audio", fake_download_audio)

    async with AsyncClient(app=app, base_url="http://test") as ac:
        # First submission should succeed
        resp1 = await ac.post("/api/v1/tracks/submit", json={"url": "https://www.youtube.com/watch?v=abc123"})
        assert resp1.status_code == status.HTTP_200_OK
        data1 = resp1.json()
        assert data1["title"] == "Test Title"
        track_id = data1["id"]
        assert isinstance(track_id, int)

        # Duplicate submission should conflict
        resp2 = await ac.post("/api/v1/tracks/submit", json={"url": "https://www.youtube.com/watch?v=abc123"})
        assert resp2.status_code == status.HTTP_409_CONFLICT

    # Clean override
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_submit_track_invalid_url(monkeypatch):
    user = await _ensure_user("tester2", "tester2@example.com")

    async def fake_current_user():
        return user

    app.dependency_overrides[get_current_user] = fake_current_user
    app.dependency_overrides[get_db] = override_db_dep

    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/api/v1/tracks/submit", json={"url": "https://example.com/not-allowed"})
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_random_next_returns_id_when_track_exists(monkeypatch):
    # Stub queue to return a fixed ID so we avoid DB I/O in this test
    from app.services import queue_service as qs_mod
    from types import SimpleNamespace

    async def fake_generate_queue(size: int | None = None):
        return [SimpleNamespace(id=424242)]

    monkeypatch.setattr(qs_mod.queue_service, "generate_queue", fake_generate_queue)

    async with AsyncClient(app=app, base_url="http://test") as ac:
        r = await ac.post("/api/v1/tracks/queue/random-next")
        assert r.status_code == status.HTTP_200_OK
        assert r.json()["queued_track_id"] == 424242


