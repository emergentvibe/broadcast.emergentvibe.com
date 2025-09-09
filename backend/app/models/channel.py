from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, func
from sqlalchemy.orm import relationship
from ..core.database import Base


class Channel(Base):
    __tablename__ = "channels"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    platform = Column(String, nullable=False)  # 'youtube' or 'soundcloud'
    channel_url = Column(String, nullable=False, unique=True)
    channel_id = Column(String, nullable=False)  # Platform-specific channel ID
    is_active = Column(Boolean, nullable=False, server_default='true', default=True)
    last_checked = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String, default="")
    
    # User and timestamps
    subscribed_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    subscriber = relationship("User", back_populates="channels")
    
    def __repr__(self):
        return f"<Channel(id={self.id}, name='{self.name}', platform='{self.platform}')>"
