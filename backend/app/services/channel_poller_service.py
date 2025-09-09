import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..core.database import AsyncSessionLocal
from ..models.channel import Channel
from ..models.track import Track
from ..models.user import User
from .download_service import download_service

logger = logging.getLogger(__name__)


class ChannelPollerService:
    def __init__(self):
        self.is_running = False
        self.poll_interval = 1800  # 30 minutes in seconds
        self.max_content_age_hours = 24  # Only fetch content from last 24 hours
        
    async def start_polling(self):
        """Start the background channel polling service"""
        if self.is_running:
            logger.warning("Channel poller service is already running")
            return
            
        self.is_running = True
        logger.info("Starting channel poller service")
        
        # Start the polling loop
        asyncio.create_task(self._polling_loop())
        
    async def stop_polling(self):
        """Stop the background channel polling service"""
        self.is_running = False
        logger.info("Stopping channel poller service")
        
    async def _polling_loop(self):
        """Main polling loop that runs continuously"""
        while self.is_running:
            try:
                await self._poll_all_channels()
                logger.info(f"Channel polling completed, waiting {self.poll_interval} seconds")
                await asyncio.sleep(self.poll_interval)
            except Exception as e:
                logger.error(f"Error in channel polling loop: {e}")
                await asyncio.sleep(60)  # Wait 1 minute before retrying
                
    async def _poll_all_channels(self):
        """Poll all active channels for new content"""
        async with AsyncSessionLocal() as db:
            # Get all active channels
            stmt = select(Channel).where(Channel.is_active == True)
            result = await db.execute(stmt)
            channels = result.scalars().all()
            
            logger.info(f"Polling {len(channels)} active channels")
            
            for channel in channels:
                try:
                    await self._poll_channel(channel, db)
                except Exception as e:
                    logger.error(f"Error polling channel {channel.name}: {e}")
                    await self._update_channel_error(channel.id, str(e), db)
                    
    async def _poll_channel(self, channel: Channel, db: AsyncSession):
        """Poll a single channel for new content"""
        logger.info(f"Polling channel: {channel.name} ({channel.platform})")
        
        try:
            # Fetch recent content from the channel
            content_items = await download_service.fetch_channel_content(channel.channel_url)
            
            # Process each content item
            new_tracks_count = 0
            for item in content_items:
                if await self._should_process_content_item(item, channel, db):
                    await self._process_content_item(item, channel, db)
                    new_tracks_count += 1
                    
            # Update channel last_checked timestamp
            channel.last_checked = datetime.utcnow()
            channel.last_error = ""  # Clear any previous errors
            await db.commit()
            
            if new_tracks_count > 0:
                logger.info(f"Added {new_tracks_count} new tracks from channel {channel.name}")
            else:
                logger.info(f"No new content found for channel {channel.name}")
                
        except Exception as e:
            logger.error(f"Error polling channel {channel.name}: {e}")
            raise
            
    async def _should_process_content_item(self, item: Dict[str, Any], channel: Channel, db: AsyncSession) -> bool:
        """Check if a content item should be processed (not duplicate, within time window, etc.)"""
        
        # Check if track already exists
        existing_stmt = select(Track).where(Track.original_url == item['url'])
        existing_result = await db.execute(existing_stmt)
        if existing_result.scalar_one_or_none():
            return False
            
        # Check if content is recent enough (within max_content_age_hours)
        if 'upload_date' in item:
            try:
                upload_date = datetime.strptime(item['upload_date'], '%Y%m%d')
                age_hours = (datetime.now() - upload_date).total_seconds() / 3600
                if age_hours > self.max_content_age_hours:
                    return False
            except (ValueError, TypeError):
                # If we can't parse the date, process it anyway
                pass
                
        # Check duration limit
        duration = item.get('duration', 0)
        if duration > 600:  # 10 minutes max
            return False
            
        return True
        
    async def _process_content_item(self, item: Dict[str, Any], channel: Channel, db: AsyncSession):
        """Process a single content item and create a track"""
        
        # Get the user who linked this channel
        user_stmt = select(User).where(User.id == channel.subscribed_by)
        user_result = await db.execute(user_stmt)
        user = user_result.scalar_one()
        
        if not user:
            logger.error(f"User not found for channel {channel.id}")
            return
            
        # Create track record
        track = Track(
            title=item.get('title') or 'Unknown Title',
            artist=item.get('uploader') or 'Unknown Artist',
            duration=item.get('duration', 0),
            file_path="",  # Will be set after download
            original_url=item['url'],
            platform=channel.platform,
            content_type="Music",  # Default, can be updated later
            tags=item.get('tags', []),
            description=item.get('description', ''),
            thumbnail_url=item.get('thumbnail', ''),
            in_rotation=True,
            is_music=True,  # Default for channel content
            is_speech=False,
            is_advert=False,
            has_video=channel.platform == 'youtube',
            audio_only=False,
            submitted_by=user.id
        )
        
        db.add(track)
        await db.commit()
        await db.refresh(track)
        
        # Queue the track for download
        try:
            file_path = await download_service.download_audio(item['url'], track.id)
            track.file_path = file_path
            await db.commit()
            logger.info(f"Downloaded track: {track.title} by {track.artist}")
        except Exception as e:
            logger.error(f"Failed to download track {track.title}: {e}")
            # Remove the track if download failed
            await db.delete(track)
            await db.commit()
            
    async def _update_channel_error(self, channel_id: int, error: str, db: AsyncSession):
        """Update channel with error information"""
        channel_stmt = select(Channel).where(Channel.id == channel_id)
        channel_result = await db.execute(channel_stmt)
        channel = channel_result.scalar_one()
        
        if channel:
            channel.last_error = error
            channel.last_checked = datetime.utcnow()
            await db.commit()
            
    async def manual_poll_channel(self, channel_id: int) -> Dict[str, Any]:
        """Manually poll a specific channel (for admin use)"""
        async with AsyncSessionLocal() as db:
            channel_stmt = select(Channel).where(Channel.id == channel_id)
            channel_result = await db.execute(channel_stmt)
            channel = channel_result.scalar_one()
            
            if not channel:
                return {"error": "Channel not found"}
                
            try:
                await self._poll_channel(channel, db)
                return {
                    "success": True,
                    "message": f"Successfully polled channel {channel.name}",
                    "last_checked": channel.last_checked.isoformat() if channel.last_checked else None
                }
            except Exception as e:
                return {"error": f"Failed to poll channel: {str(e)}"}


# Global instance
channel_poller_service = ChannelPollerService()
