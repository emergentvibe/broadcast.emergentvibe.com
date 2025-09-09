from sqlalchemy import Column, Integer, String, DateTime, func
from sqlalchemy.orm import relationship
from ..core.database import Base


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    tracks = relationship("Track", back_populates="submitter")
    channels = relationship("Channel", back_populates="subscriber")
    broadcasts = relationship("Broadcast", back_populates="creator")
    
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}')>"

