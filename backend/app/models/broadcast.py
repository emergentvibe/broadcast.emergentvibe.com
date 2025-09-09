from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, func
from sqlalchemy.orm import relationship
from ..core.database import Base


class Broadcast(Base):
    __tablename__ = "broadcasts"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)  # "Morning News", "Evening Music Video Block"
    start_time = Column(DateTime(timezone=True), nullable=False)  # When broadcast starts
    duration = Column(Integer, nullable=False)  # Duration in minutes
    is_video = Column(Boolean, nullable=False, default=False)  # Video broadcast or audio-only
    is_recurring = Column(Boolean, nullable=False, default=False)  # One-time or recurring
    recurrence_pattern = Column(String, nullable=True)  # "daily", "weekly", "monthly"
    is_active = Column(Boolean, nullable=False, default=True)  # Can be disabled
    
    # Metadata
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    creator = relationship("User", back_populates="broadcasts")
    playlist = relationship("BroadcastPlaylist", back_populates="broadcast", order_by="BroadcastPlaylist.order")
    
    def __repr__(self):
        return f"<Broadcast(id={self.id}, name='{self.name}', start_time='{self.start_time}')>"


class BroadcastPlaylist(Base):
    __tablename__ = "broadcast_playlists"
    
    id = Column(Integer, primary_key=True, index=True)
    broadcast_id = Column(Integer, ForeignKey("broadcasts.id"), nullable=False)
    track_id = Column(Integer, ForeignKey("tracks.id"), nullable=False)
    order = Column(Integer, nullable=False)  # Order in playlist (0, 1, 2, ...)
    
    # Relationships
    broadcast = relationship("Broadcast", back_populates="playlist")
    track = relationship("Track")
    
    def __repr__(self):
        return f"<BroadcastPlaylist(broadcast_id={self.broadcast_id}, track_id={self.track_id}, order={self.order})>"