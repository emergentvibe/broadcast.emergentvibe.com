from sqlalchemy import Column, Integer, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from ..core.database import Base


class PlayoutState(Base):
    __tablename__ = "playout_state"

    id = Column(Integer, primary_key=True, index=True, default=1)
    current_track_id = Column(Integer, ForeignKey("tracks.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    current_track = relationship("Track")



