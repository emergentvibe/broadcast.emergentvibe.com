from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, func, Float, Boolean
from sqlalchemy.orm import relationship
from ..core.database import Base


class Track(Base):
    __tablename__ = "tracks"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    artist = Column(String, nullable=False)
    duration = Column(Float, nullable=False)  # Duration in seconds
    file_path = Column(String, nullable=False)
    original_url = Column(String, nullable=False)
    platform = Column(String, nullable=False)  # 'soundcloud' or 'youtube'
    content_type = Column(String, default="Music")  # Deprecated: use flags below
    tags = Column(JSON, default=list)  # Store as JSON array
    description = Column(String, default="")
    thumbnail_url = Column(String, default="")
    in_rotation = Column(Boolean, nullable=False, server_default='true', default=True)
    # Classification flags
    is_music = Column(Boolean, nullable=False, server_default='true', default=True)
    is_speech = Column(Boolean, nullable=False, server_default='false', default=False)
    is_advert = Column(Boolean, nullable=False, server_default='false', default=False)
    has_video = Column(Boolean, nullable=False, server_default='false', default=False)
    audio_only = Column(Boolean, nullable=False, server_default='false', default=False)
    
    # Fair rotation tracking
    play_count = Column(Integer, default=0)
    last_played = Column(DateTime(timezone=True), nullable=True)
    
    # User and timestamps
    submitted_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    submitter = relationship("User", back_populates="tracks")
    play_history = relationship("PlayHistory", back_populates="track")
    
    def __repr__(self):
        return f"<Track(id={self.id}, title='{self.title}', artist='{self.artist}')>"

