from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .core.config import settings
from .core.database import init_db

# Ensure models are imported so metadata is ready for init_db
from . import models  # noqa: F401
from .api.routes import users as users_routes
from .api.routes import tracks as tracks_routes
from .api.routes import stream as stream_routes
from .api.routes import channels as channels_routes
from .api.routes import broadcasts as broadcasts_routes
from .services.channel_poller_service import channel_poller_service


app = FastAPI(title="Emergent Vibe API", version="0.1.0")


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# API routes
app.include_router(users_routes.router, prefix=f"{settings.api_v1_prefix}/users", tags=["users"]) 
app.include_router(tracks_routes.router, prefix=f"{settings.api_v1_prefix}/tracks", tags=["tracks"]) 
app.include_router(stream_routes.router, prefix=f"{settings.api_v1_prefix}/stream", tags=["stream"]) 
app.include_router(channels_routes.router, prefix=f"{settings.api_v1_prefix}/channels", tags=["channels"]) 
app.include_router(broadcasts_routes.router, prefix=f"{settings.api_v1_prefix}/broadcasts", tags=["broadcasts"]) 


# Static HLS stream files
app.mount("/streams", StaticFiles(directory="media/streams"), name="streams")


@app.on_event("startup")
async def on_startup() -> None:
    print("Starting application...")
    await init_db()
    print("Database initialized")
    # Start the channel poller service
    print("Starting channel poller service...")
    await channel_poller_service.start_polling()
    print("Channel poller service started")
    print("Application startup complete")


@app.on_event("shutdown")
async def on_shutdown() -> None:
    print("Shutting down application...")
    # Stop the channel poller service
    await channel_poller_service.stop_polling()
    print("Channel poller service stopped")


