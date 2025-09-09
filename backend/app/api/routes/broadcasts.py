from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload
from typing import List
from datetime import datetime
from pydantic import BaseModel

from ...core.database import get_db
from ...models.broadcast import Broadcast, BroadcastPlaylist
from ...models.track import Track
from ...models.user import User
from ...core.auth import get_current_user


router = APIRouter()


class BroadcastCreateRequest(BaseModel):
    name: str
    start_time: datetime  # ISO format: "2025-09-09T15:00:00Z"
    duration: int  # Duration in minutes
    is_video: bool = False  # Video broadcast or audio-only
    track_ids: List[int] = []  # List of track IDs for the playlist


class BroadcastResponse(BaseModel):
    id: int
    name: str
    start_time: datetime
    duration: int
    is_video: bool
    is_recurring: bool
    is_active: bool
    created_by: int
    creator_username: str
    track_count: int
    
    class Config:
        from_attributes = True


class BroadcastDetailResponse(BaseModel):
    id: int
    name: str
    start_time: datetime
    duration: int
    is_video: bool
    is_recurring: bool
    is_active: bool
    created_by: int
    creator_username: str
    tracks: List[dict]  # Track info with order
    
    class Config:
        from_attributes = True


@router.post("/", response_model=BroadcastResponse)
async def create_broadcast(
    request: BroadcastCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new scheduled broadcast"""
    
    # Only allow admin user
    if (current_user.username or "").lower() != "emergentvibe":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    
    # Create broadcast record
    broadcast = Broadcast(
        name=request.name,
        start_time=request.start_time,
        duration=request.duration,
        is_video=request.is_video,
        created_by=current_user.id
    )
    
    db.add(broadcast)
    await db.flush()  # Get the ID
    
    # Add tracks to playlist
    for order, track_id in enumerate(request.track_ids):
        # Verify track exists
        track_stmt = select(Track).where(Track.id == track_id)
        track_result = await db.execute(track_stmt)
        track = track_result.scalar_one_or_none()
        
        if track:
            playlist_item = BroadcastPlaylist(
                broadcast_id=broadcast.id,
                track_id=track_id,
                order=order
            )
            db.add(playlist_item)
    
    await db.commit()
    await db.refresh(broadcast)
    
    return BroadcastResponse(
        id=broadcast.id,
        name=broadcast.name,
        start_time=broadcast.start_time,
        duration=broadcast.duration,
        is_video=broadcast.is_video,
        is_recurring=broadcast.is_recurring,
        is_active=broadcast.is_active,
        created_by=broadcast.created_by,
        creator_username=current_user.username,
        track_count=len(request.track_ids)
    )


@router.get("/", response_model=List[BroadcastResponse])
async def list_broadcasts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all broadcasts"""
    
    stmt = (
        select(Broadcast)
        .options(selectinload(Broadcast.creator))
        .order_by(Broadcast.start_time.desc())
        .limit(50)
    )
    
    result = await db.execute(stmt)
    broadcasts = result.scalars().all()
    
    broadcast_responses = []
    for broadcast in broadcasts:
        # Count tracks in playlist
        count_stmt = select(BroadcastPlaylist).where(BroadcastPlaylist.broadcast_id == broadcast.id)
        count_result = await db.execute(count_stmt)
        track_count = len(count_result.scalars().all())
        
        broadcast_responses.append(BroadcastResponse(
            id=broadcast.id,
            name=broadcast.name,
            start_time=broadcast.start_time,
            duration=broadcast.duration,
            is_video=broadcast.is_video,
            is_recurring=broadcast.is_recurring,
            is_active=broadcast.is_active,
            created_by=broadcast.created_by,
            creator_username=broadcast.creator.username,
            track_count=track_count
        ))
    
    return broadcast_responses


@router.get("/{broadcast_id}", response_model=BroadcastDetailResponse)
async def get_broadcast(
    broadcast_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get broadcast details with playlist"""
    
    stmt = (
        select(Broadcast)
        .where(Broadcast.id == broadcast_id)
        .options(selectinload(Broadcast.creator))
    )
    result = await db.execute(stmt)
    broadcast = result.scalar_one_or_none()
    
    if not broadcast:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Broadcast not found")
    
    # Get playlist with tracks
    playlist_stmt = (
        select(BroadcastPlaylist)
        .where(BroadcastPlaylist.broadcast_id == broadcast_id)
        .options(selectinload(BroadcastPlaylist.track))
        .order_by(BroadcastPlaylist.order)
    )
    playlist_result = await db.execute(playlist_stmt)
    playlist_items = playlist_result.scalars().all()
    
    tracks = []
    for item in playlist_items:
        if item.track:
            tracks.append({
                "id": item.track.id,
                "title": item.track.title,
                "artist": item.track.artist,
                "duration": item.track.duration,
                "order": item.order
            })
    
    return BroadcastDetailResponse(
        id=broadcast.id,
        name=broadcast.name,
        start_time=broadcast.start_time,
        duration=broadcast.duration,
        is_video=broadcast.is_video,
        is_recurring=broadcast.is_recurring,
        is_active=broadcast.is_active,
        created_by=broadcast.created_by,
        creator_username=broadcast.creator.username,
        tracks=tracks
    )


@router.delete("/{broadcast_id}")
async def delete_broadcast(
    broadcast_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a broadcast"""
    
    # Only allow admin user
    if (current_user.username or "").lower() != "emergentvibe":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    
    # Delete playlist items first (foreign key constraint)
    await db.execute(
        delete(BroadcastPlaylist).where(BroadcastPlaylist.broadcast_id == broadcast_id)
    )
    
    # Delete broadcast
    result = await db.execute(
        delete(Broadcast).where(Broadcast.id == broadcast_id)
    )
    
    if result.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Broadcast not found")
    
    await db.commit()
    return {"message": "Broadcast deleted successfully"}


@router.get("/active/current")
async def get_active_broadcast(db: AsyncSession = Depends(get_db)):
    """Get currently active broadcast (if any)"""
    
    from ...services.queue_service import queue_service
    
    active_broadcast = await queue_service.get_active_broadcast()
    
    if not active_broadcast:
        return {"active_broadcast": None}
    
    # Get broadcast details
    stmt = (
        select(Broadcast)
        .where(Broadcast.id == active_broadcast.id)
        .options(selectinload(Broadcast.creator))
    )
    result = await db.execute(stmt)
    broadcast = result.scalar_one()
    
    return {
        "active_broadcast": {
            "id": broadcast.id,
            "name": broadcast.name,
            "start_time": broadcast.start_time,
            "duration": broadcast.duration,
            "is_video": broadcast.is_video,
            "creator_username": broadcast.creator.username
        }
    }