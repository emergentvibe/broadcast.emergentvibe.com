import asyncio
import os
import random
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload

from ..models.track import Track
from ..models.play_history import PlayHistory
from ..core.database import AsyncSessionLocal


class QueueService:
    def __init__(self):
        self.current_queue: List[Track] = []
        self.current_track: Optional[Track] = None
        self.queue_size = 20
        # UTC video hours
        self.video_hours_utc = {8, 13, 20}

    def _is_video_hour_utc(self, now: Optional[datetime] = None) -> bool:
        current = now or datetime.now(timezone.utc)
        return current.hour in self.video_hours_utc
    
    def calculate_track_weight(self, track: Track) -> float:
        """Calculate weight for fair rotation algorithm"""
        # Base weight inversely proportional to play count
        base_weight = 1.0 / (track.play_count + 1)
        
        # Time factor - boost tracks not played recently
        if track.last_played:
            now_utc = datetime.now(timezone.utc)
            last_played = track.last_played
            if getattr(last_played, 'tzinfo', None) is None:
                last_played = last_played.replace(tzinfo=timezone.utc)
            hours_since_played = (now_utc - last_played).total_seconds() / 3600
            # Gradually increase weight over 24 hours, cap at 2x boost
            time_factor = min(1.0 + (hours_since_played / 24.0), 2.0)
        else:
            time_factor = 2.0  # Never played gets max boost
        
        # User balance factor (could be expanded later)
        user_factor = 1.0
        
        return base_weight * time_factor * user_factor
    
    async def get_available_tracks(self, exclude_recent_hours: int = 1) -> List[Track]:
        """Get tracks that are eligible for queueing"""
        async with AsyncSessionLocal() as session:
            cutoff_time = datetime.utcnow() - timedelta(hours=exclude_recent_hours)
            is_video_hour = self._is_video_hour_utc()

            def filter_existing(tracks: List[Track]) -> List[Track]:
                allowed: List[Track] = []
                for t in tracks:
                    if not t.file_path:
                        continue
                    if os.path.isabs(t.file_path) and os.path.exists(t.file_path):
                        allowed.append(t)
                        continue
                    # Allow relative media paths under mounted media dir
                    if t.file_path.startswith("media/"):
                        allowed.append(t)
                        continue
                    if os.path.exists(t.file_path):
                        allowed.append(t)
                return allowed

            # First pass: exclude recently played
            base_filters = [
                or_(Track.last_played.is_(None), Track.last_played < cutoff_time),
                Track.in_rotation.is_(True),
            ]
            if is_video_hour:
                # Only non-music video content during video hours
                base_filters.append(and_(Track.has_video.is_(True), Track.is_music.is_(False)))
            else:
                # Music-only hours
                base_filters.append(Track.is_music.is_(True))

            stmt_recent = (
                select(Track)
                .where(and_(*base_filters))
                .options(selectinload(Track.submitter))
            )
            result = await session.execute(stmt_recent)
            recent_tracks = result.scalars().all()
            recent_tracks = filter_existing(recent_tracks)

            if recent_tracks:
                return list(recent_tracks)

            # Fallback: allow any track that exists on disk
            all_filters = [Track.in_rotation.is_(True)]
            if is_video_hour:
                all_filters.append(and_(Track.has_video.is_(True), Track.is_music.is_(False)))
            else:
                all_filters.append(Track.is_music.is_(True))

            stmt_all = (
                select(Track)
                .where(and_(*all_filters))
                .options(selectinload(Track.submitter))
            )
            result = await session.execute(stmt_all)
            all_tracks = result.scalars().all()
            all_tracks = filter_existing(all_tracks)
            return list(all_tracks)
    
    async def select_next_track(self, available_tracks: Optional[List[Track]] = None) -> Optional[Track]:
        """Select next track using fair rotation algorithm"""
        if available_tracks is None:
            available_tracks = await self.get_available_tracks()
        
        if not available_tracks:
            return None
        
        # Calculate weights for all tracks
        weights = [self.calculate_track_weight(track) for track in available_tracks]
        
        # Use weighted random selection
        selected_track = random.choices(available_tracks, weights=weights, k=1)[0]
        return selected_track
    
    async def generate_queue(self, size: Optional[int] = None) -> List[Track]:
        """Generate a new queue of tracks"""
        if size is None:
            size = self.queue_size
        
        queue = []
        available_tracks = await self.get_available_tracks()
        
        for _ in range(size):
            if not available_tracks:
                # If we've exhausted available tracks (e.g., all recently played), fallback to all
                available_tracks = await self.get_available_tracks(exclude_recent_hours=0)
                if not available_tracks:
                    break
                
            selected = await self.select_next_track(available_tracks)
            if selected:
                queue.append(selected)
                # Remove from available to avoid immediate repeats
                available_tracks = [t for t in available_tracks if t.id != selected.id]
        
        return queue
    
    async def update_current_queue(self) -> None:
        """Update the current queue"""
        self.current_queue = await self.generate_queue()
    
    async def get_next_track(self) -> Optional[Track]:
        """Get the next track to play"""
        if not self.current_queue:
            await self.update_current_queue()
        
        if self.current_queue:
            return self.current_queue.pop(0)

        # Hard fallback: allow immediate repeats by refilling from all tracks
        available_tracks = await self.get_available_tracks(exclude_recent_hours=0)
        if available_tracks:
            self.current_queue = list(available_tracks[: self.queue_size])
            return self.current_queue.pop(0) if self.current_queue else None
        
        return None
    
    async def mark_track_played(self, track: Track) -> None:
        """Mark a track as played and update statistics"""
        async with AsyncSessionLocal() as session:
            # Update track statistics
            track.play_count += 1
            track.last_played = datetime.utcnow()
            
            # Add to play history
            play_record = PlayHistory(
                track_id=track.id,
                queue_position=0,  # Could be enhanced to track actual position
                played_at=datetime.utcnow()
            )
            
            session.add(play_record)
            await session.merge(track)
            await session.commit()
    
    async def get_queue_preview(self, limit: int = 10) -> List[Track]:
        """Get preview of upcoming tracks"""
        if len(self.current_queue) < limit:
            await self.update_current_queue()
        
        return self.current_queue[:limit]
    
    async def get_recent_plays(self, limit: int = 10) -> List[PlayHistory]:
        """Get recently played tracks"""
        async with AsyncSessionLocal() as session:
            stmt = (
                select(PlayHistory)
                .options(selectinload(PlayHistory.track).selectinload(Track.submitter))
                .order_by(PlayHistory.played_at.desc())
                .limit(limit)
            )
            
            result = await session.execute(stmt)
            return list(result.scalars().all())


# Global instance
queue_service = QueueService()
