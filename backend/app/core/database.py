from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from .config import settings

# Sync database setup (for migrations)
engine = create_engine(settings.database_url, connect_args={"sslmode": "prefer"} if "supabase.co" in settings.database_url else {})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Async database setup (for main app)
async_engine = create_async_engine(
    settings.database_url.replace("postgresql://", "postgresql+asyncpg://"),
    echo=True,
    connect_args={"ssl": "prefer"} if "supabase.co" in settings.database_url else {}
)
AsyncSessionLocal = async_sessionmaker(
    async_engine, 
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()


# Dependency for getting database session
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# Initialize database
async def init_db():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Safe, idempotent DDL to add new columns if missing
        try:
            await conn.execute(
                "ALTER TABLE tracks ADD COLUMN IF NOT EXISTS in_rotation BOOLEAN NOT NULL DEFAULT TRUE;"
            )
        except Exception:
            pass
        # Clean up old track columns and add simplified broadcast system
        cleanup_ddl = [
            # Remove old complex flags if they exist
            "ALTER TABLE tracks DROP COLUMN IF EXISTS is_music;",
            "ALTER TABLE tracks DROP COLUMN IF EXISTS is_speech;", 
            "ALTER TABLE tracks DROP COLUMN IF EXISTS is_advert;",
            "ALTER TABLE tracks DROP COLUMN IF EXISTS audio_only;",
            "ALTER TABLE tracks DROP COLUMN IF EXISTS radio_friendly;",
            "ALTER TABLE tracks DROP COLUMN IF EXISTS tv_friendly;",
            "ALTER TABLE tracks DROP COLUMN IF EXISTS video_hour_priority;",
            "ALTER TABLE tracks DROP COLUMN IF EXISTS radio_hour_priority;",
            # Add simplified broadcast columns
            "ALTER TABLE tracks ADD COLUMN IF NOT EXISTS has_video BOOLEAN NOT NULL DEFAULT FALSE;",
        ]
        for ddl in cleanup_ddl:
            try:
                await conn.execute(ddl)
            except Exception:
                pass

