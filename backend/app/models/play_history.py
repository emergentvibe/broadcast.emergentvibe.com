from sqlalchemy import Column, Integer, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from ..core.database import Base


class PlayHistory(Base):
    __tablename__ = "play_history"
    
    id = Column(Integer, primary_key=True, index=True)
    track_id = Column(Integer, ForeignKey("tracks.id"), nullable=False)
    played_at = Column(DateTime(timezone=True), server_default=func.now())
    queue_position = Column(Integer, nullable=False)
    
    # Relationships
    track = relationship("Track", back_populates="play_history")
    
    def __repr__(self):
        return f"<PlayHistory(id={self.id}, track_id={self.track_id}, played_at='{self.played_at}')>"

