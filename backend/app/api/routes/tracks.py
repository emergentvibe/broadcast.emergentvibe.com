from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
from pydantic import BaseModel, HttpUrl

from ...core.database import get_db
from ...models.track import Track
from ...models.user import User
from ...core.auth import get_current_user
from ...services.download_service import download_service
from ...services.queue_service import queue_service
from ...services.playout_service import playout_service


router = APIRouter()


class TrackSubmissionRequest(BaseModel):
    url: HttpUrl
    content_type: str = "Music"  # Music, Podcast, Advert, News, Long Form
    has_video: bool | None = None  # Auto-detected if None


class TrackResponse(BaseModel):
    id: int
    title: str
    artist: str
    duration: float
    platform: str
    content_type: str  # Music, Podcast, Advert, News, Long Form
    tags: List[str]
    play_count: int
    submitted_by: int
    submitter_username: str
    in_rotation: bool
    has_video: bool
    
    class Config:
        from_attributes = True
class TracksCountResponse(BaseModel):
    count: int



class QueueResponse(BaseModel):
    current_track: TrackResponse | None
    upcoming_tracks: List[TrackResponse]


@router.post("/submit", response_model=TrackResponse)
async def submit_track(
    request: TrackSubmissionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Submit a new track from SoundCloud or YouTube"""
    
    # Validate URL
    url_str = str(request.url)
    if not download_service.is_valid_url(url_str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL must be from SoundCloud or YouTube"
        )
    
    # Current user is authenticated via Supabase and ensured to exist in DB
    user = current_user
    
    # Check if track already exists
    existing_stmt = select(Track).where(Track.original_url == url_str)
    existing_result = await db.execute(existing_stmt)
    existing_track = existing_result.scalar_one_or_none()
    
    if existing_track:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Track already exists in database"
        )
    
    try:
        # Extract metadata
        metadata = await download_service.extract_metadata(url_str)
        # Auto-detect has_video if not specified
        platform = metadata['platform']
        has_video = request.has_video if request.has_video is not None else (
            'youtube' in platform
        )
        
        # Validate content_type
        valid_types = {"Music", "Podcast", "Advert", "News", "Long Form"}
        content_type = request.content_type if request.content_type in valid_types else "Music"
        
        # Auto-enable rotation for Music & Adverts, disable for others by default
        in_rotation = content_type in {"Music", "Advert"}
        
        # Create track record
        track = Track(
            title=metadata['title'],
            artist=metadata['artist'],
            duration=metadata['duration'],
            original_url=url_str,
            platform=metadata['platform'],
            tags=metadata['tags'],
            description=metadata['description'],
            thumbnail_url=metadata['thumbnail_url'],
            submitted_by=user.id,
            file_path="",  # Will be set after download
            content_type=content_type,
            has_video=has_video,
            in_rotation=in_rotation,
        )
        
        db.add(track)
        await db.flush()  # Get the ID
        
        # Download the audio file
        file_path = await download_service.download_audio(url_str, track.id)
        track.file_path = file_path
        
        await db.commit()
        await db.refresh(track)
        
        # Return response with submitter info
        return TrackResponse(
            id=track.id,
            title=track.title,
            artist=track.artist,
            duration=track.duration,
            platform=track.platform,
            content_type=track.content_type,
            tags=track.tags,
            play_count=track.play_count,
            submitted_by=track.submitted_by,
            submitter_username=user.username,
            in_rotation=track.in_rotation,
            has_video=track.has_video,
        )
        
    except ValueError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process track: {str(e)}"
        )


@router.get("/", response_model=List[TrackResponse])
async def get_tracks(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """Get all tracks with pagination"""
    
    stmt = (
        select(Track)
        .join(User)
        .offset(offset)
        .limit(limit)
        .order_by(Track.created_at.desc())
    )
    
    result = await db.execute(stmt)
    tracks = result.scalars().all()
    
    # Convert to response format
    track_responses = []
    for track in tracks:
        # Get submitter info
        user_stmt = select(User).where(User.id == track.submitted_by)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()
        
        track_responses.append(TrackResponse(
            id=track.id,
            title=track.title,
            artist=track.artist,
            duration=track.duration,
            platform=track.platform,
            content_type=track.content_type,
            tags=track.tags,
            play_count=track.play_count,
            submitted_by=track.submitted_by,
            submitter_username=user.username,
            in_rotation=track.in_rotation,
            has_video=getattr(track, 'has_video', False),
        ))
    
    return track_responses


@router.get("/count", response_model=TracksCountResponse)
async def get_tracks_count(
    db: AsyncSession = Depends(get_db)
):
    stmt = select(func.count()).select_from(Track)
    result = await db.execute(stmt)
    return TracksCountResponse(count=result.scalar_one())


@router.get("/queue", response_model=QueueResponse)
async def get_queue():
    """Get current playing track and upcoming queue"""
    
    upcoming = await queue_service.get_queue_preview(limit=10)
    
    # Convert to response format - simplified for now
    upcoming_responses = []
    for track in upcoming:
        upcoming_responses.append(TrackResponse(
            id=track.id,
            title=track.title,
            artist=track.artist,
            duration=track.duration,
            platform=track.platform,
            content_type=track.content_type,
            tags=track.tags,
            play_count=track.play_count,
            submitted_by=track.submitted_by,
            submitter_username="Unknown",  # Would need to join with user
            in_rotation=track.in_rotation,
            has_video=track.has_video
        ))
    
    return QueueResponse(
        current_track=None,  # Would be set by streaming service
        upcoming_tracks=upcoming_responses
    )


@router.post("/queue/random-next")
async def queue_random_next():
    """Pick a random track from submissions and push it to the front of the queue."""
    # Generate a small queue and move one to the front
    upcoming = await queue_service.generate_queue(size=1)
    if upcoming:
        # Prepend to current queue
        queue_service.current_queue = list(upcoming) + queue_service.current_queue
        return {"queued_track_id": upcoming[0].id}
    return {"queued_track_id": None}


@router.get("/{track_id}", response_model=TrackResponse)
async def get_track(
    track_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific track by ID"""
    
    stmt = select(Track).where(Track.id == track_id)
    result = await db.execute(stmt)
    track = result.scalar_one_or_none()
    
    if not track:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Track not found"
        )
    
    # Get submitter info
    user_stmt = select(User).where(User.id == track.submitted_by)
    user_result = await db.execute(user_stmt)
    user = user_result.scalar_one()
    
    return TrackResponse(
        id=track.id,
        title=track.title,
        artist=track.artist,
        duration=track.duration,
        platform=track.platform,
        content_type=track.content_type,
        tags=track.tags,
        play_count=track.play_count,
        submitted_by=track.submitted_by,
        submitter_username=user.username,
        in_rotation=track.in_rotation,
    )


class RotationUpdateRequest(BaseModel):
    in_rotation: bool


@router.patch("/{track_id}/rotation")
async def update_rotation(
    track_id: int,
    request: RotationUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only allow admin user
    if (current_user.username or "").lower() != "emergentvibe":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    stmt = select(Track).where(Track.id == track_id)
    result = await db.execute(stmt)
    track = result.scalar_one_or_none()
    if not track:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Track not found")

    track.in_rotation = bool(request.in_rotation)
    await db.merge(track)
    await db.commit()
    await db.refresh(track)

    # Remove from in-memory queue if disabled
    if not track.in_rotation:
        queue_service.current_queue = [t for t in queue_service.current_queue if t.id != track.id]
        # If it's currently playing, skip immediately
        if queue_service.current_track and queue_service.current_track.id == track.id:
            try:
                await playout_service.skip_current()
            except Exception:
                pass

    # Return updated
    submitter_stmt = select(User).where(User.id == track.submitted_by)
    user_result = await db.execute(submitter_stmt)
    submitter = user_result.scalar_one()

    return TrackResponse(
        id=track.id,
        title=track.title,
        artist=track.artist,
        duration=track.duration,
        platform=track.platform,
        content_type=track.content_type,
        tags=track.tags,
        play_count=track.play_count,
        submitted_by=track.submitted_by,
        submitter_username=submitter.username,
        in_rotation=track.in_rotation,
        is_music=getattr(track, 'is_music', None),
        is_speech=getattr(track, 'is_speech', None),
        is_advert=getattr(track, 'is_advert', None),
        has_video=getattr(track, 'has_video', None),
        audio_only=getattr(track, 'audio_only', None),
    )


class FlagsUpdateRequest(BaseModel):
    is_music: bool | None = None
    is_speech: bool | None = None
    is_advert: bool | None = None
    has_video: bool | None = None
    audio_only: bool | None = None


@router.patch("/{track_id}/flags", response_model=TrackResponse)
async def update_flags(
    track_id: int,
    request: FlagsUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only allow admin user
    if (current_user.username or "").lower() != "emergentvibe":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    stmt = select(Track).where(Track.id == track_id)
    result = await db.execute(stmt)
    track = result.scalar_one_or_none()
    if not track:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Track not found")

    changed = False
    for field in ["is_music", "is_speech", "is_advert", "has_video", "audio_only"]:
        val = getattr(request, field)
        if val is not None and getattr(track, field) != bool(val):
            setattr(track, field, bool(val))
            changed = True
    if changed:
        await db.merge(track)
        await db.commit()
        await db.refresh(track)

    submitter_stmt = select(User).where(User.id == track.submitted_by)
    user_result = await db.execute(submitter_stmt)
    submitter = user_result.scalar_one()

    return TrackResponse(
        id=track.id,
        title=track.title,
        artist=track.artist,
        duration=track.duration,
        platform=track.platform,
        content_type=track.content_type,
        tags=track.tags,
        play_count=track.play_count,
        submitted_by=track.submitted_by,
        submitter_username=submitter.username,
        in_rotation=track.in_rotation,
        is_music=getattr(track, 'is_music', None),
        is_speech=getattr(track, 'is_speech', None),
        is_advert=getattr(track, 'is_advert', None),
        has_video=getattr(track, 'has_video', None),
        audio_only=getattr(track, 'audio_only', None),
    )

@router.delete("/{track_id}")
async def delete_track(
    track_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a track (admin only)"""
    
    # Only allow admin user to delete tracks
    if current_user.username != 'emergentvibe':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can delete tracks"
        )
    
    stmt = select(Track).where(Track.id == track_id)
    result = await db.execute(stmt)
    track = result.scalar_one_or_none()
    
    if not track:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Track not found"
        )
    
    # Remove file if it exists
    if track.file_path:
        try:
            import os
            if os.path.exists(track.file_path):
                os.remove(track.file_path)
        except Exception:
            pass  # Best effort cleanup
    
    await db.delete(track)
    await db.commit()
    
    return {"message": "Track deleted successfully"}