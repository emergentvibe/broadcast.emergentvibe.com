from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from pydantic import BaseModel, HttpUrl

from ...core.database import get_db
from ...models.channel import Channel
from ...models.user import User
from ...core.auth import get_current_user
from ...services.download_service import download_service
from ...services.channel_poller_service import channel_poller_service

router = APIRouter()


class ChannelSubscriptionRequest(BaseModel):
    channel_url: HttpUrl


class ChannelResponse(BaseModel):
    id: int
    name: str
    platform: str
    channel_url: str
    channel_id: str
    is_active: bool
    last_checked: str | None
    last_error: str
    subscribed_by: int
    subscriber_username: str
    created_at: str
    
    class Config:
        from_attributes = True


@router.post("/subscribe", response_model=ChannelResponse)
async def subscribe_to_channel(
    request: ChannelSubscriptionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Link a YouTube or SoundCloud channel to automatically fetch new content"""
    
    channel_url = str(request.channel_url)
    
    # Validate URL format
    if not (channel_url.startswith('https://www.youtube.com/channel/') or 
            channel_url.startswith('https://www.youtube.com/c/') or
            channel_url.startswith('https://www.youtube.com/@') or
            channel_url.startswith('https://soundcloud.com/')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL must be a YouTube channel or SoundCloud user URL"
        )
    
    # Check if already subscribed
    existing_stmt = select(Channel).where(Channel.channel_url == channel_url)
    existing_result = await db.execute(existing_stmt)
    existing_channel = existing_result.scalar_one_or_none()
    
    if existing_channel:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Channel is already linked"
        )
    
    try:
        # Extract channel metadata
        metadata = await download_service.extract_channel_metadata(channel_url)
        
        # Create channel record
        channel = Channel(
            name=metadata['name'],
            platform=metadata['platform'],
            channel_url=channel_url,
            channel_id=metadata['channel_id'],
            subscribed_by=current_user.id
        )
        
        db.add(channel)
        await db.commit()
        await db.refresh(channel)
        
        # Add subscriber username for response
        channel.subscriber_username = current_user.username
        
        return channel
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to link channel: {str(e)}"
        )


@router.get("/", response_model=List[ChannelResponse])
async def list_channels(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all linked channels (admin only)"""
    
    # Only allow admin user to list all channels
    if current_user.username != 'emergentvibe':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can list all channels"
        )
    
    from sqlalchemy.orm import selectinload
    stmt = select(Channel).options(selectinload(Channel.subscriber)).order_by(Channel.created_at.desc())
    result = await db.execute(stmt)
    channels = result.scalars().all()
    
    # Create response objects with proper subscriber usernames
    response_channels = []
    for channel in channels:
        # Get the actual subscriber
        user_stmt = select(User).where(User.id == channel.subscribed_by)
        user_result = await db.execute(user_stmt)
        subscriber = user_result.scalar_one()
        
        response_channels.append(ChannelResponse(
            id=channel.id,
            name=channel.name,
            platform=channel.platform,
            channel_url=channel.channel_url,
            channel_id=channel.channel_id,
            is_active=channel.is_active,
            last_checked=channel.last_checked.isoformat() if channel.last_checked else None,
            last_error=channel.last_error or "",
            subscribed_by=channel.subscribed_by,
            subscriber_username=subscriber.username,
            created_at=channel.created_at.isoformat()
        ))
    
    return response_channels


@router.get("/my", response_model=List[ChannelResponse])
async def list_my_channels(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List channels linked by current user"""
    
    stmt = select(Channel).where(Channel.subscribed_by == current_user.id).order_by(Channel.created_at.desc())
    result = await db.execute(stmt)
    channels = result.scalars().all()
    
    # Create response objects
    response_channels = []
    for channel in channels:
        response_channels.append(ChannelResponse(
            id=channel.id,
            name=channel.name,
            platform=channel.platform,
            channel_url=channel.channel_url,
            channel_id=channel.channel_id,
            is_active=channel.is_active,
            last_checked=channel.last_checked.isoformat() if channel.last_checked else None,
            last_error=channel.last_error or "",
            subscribed_by=channel.subscribed_by,
            subscriber_username=current_user.username,
            created_at=channel.created_at.isoformat()
        ))
    
    return response_channels


@router.patch("/{channel_id}/toggle", response_model=ChannelResponse)
async def toggle_channel(
    channel_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Toggle channel active status (admin only)"""
    
    # Only allow admin user to toggle channels
    if current_user.username != 'emergentvibe':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can toggle channels"
        )
    
    stmt = select(Channel).where(Channel.id == channel_id)
    result = await db.execute(stmt)
    channel = result.scalar_one_or_none()
    
    if not channel:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Channel not found"
        )
    
    channel.is_active = not channel.is_active
    await db.commit()
    await db.refresh(channel)
    
    # Add subscriber username for response
    channel.subscriber_username = current_user.username
    
    return channel


@router.post("/{channel_id}/poll")
async def poll_channel(
    channel_id: int,
    current_user: User = Depends(get_current_user)
):
    """Manually poll a channel for new content (admin only)"""
    
    # Only allow admin user to poll channels
    if current_user.username != 'emergentvibe':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can poll channels"
        )
    
    result = await channel_poller_service.manual_poll_channel(channel_id)
    
    if "error" in result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["error"]
        )
    
    return result


@router.delete("/{channel_id}")
async def unsubscribe_channel(
    channel_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Unlink a channel"""
    
    stmt = select(Channel).where(Channel.id == channel_id, Channel.subscribed_by == current_user.id)
    result = await db.execute(stmt)
    channel = result.scalar_one_or_none()
    
    if not channel:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Channel not found or not linked by you"
        )
    
    await db.delete(channel)
    await db.commit()
    
    return {"message": "Channel unlinked successfully"}
