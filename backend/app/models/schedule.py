from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Boolean
from sqlalchemy import Enum as SAEnum
from sqlalchemy import func
from sqlalchemy.orm import relationship
from datetime import date
from ..core.database import Base


class DaySchedule(Base):
    __tablename__ = "day_schedule"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False, unique=True, default=date.today)
    version = Column(Integer, default=1)
    status = Column(String, default="draft")  # draft | compiling | ready | active
    compiled_manifest_path = Column(String, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    slots = relationship("ScheduleSlot", back_populates="day_schedule", cascade="all, delete-orphan")


class ScheduleSlot(Base):
    __tablename__ = "schedule_slots"

    id = Column(Integer, primary_key=True, index=True)
    day_schedule_id = Column(Integer, ForeignKey("day_schedule.id"), nullable=False)
    start_at = Column(Integer, nullable=False)  # seconds from midnight
    end_at = Column(Integer, nullable=False)
    content_type = Column(String, nullable=False)  # video | audio_image | silence
    media_track_id = Column(Integer, ForeignKey("tracks.id"), nullable=True)
    overlay_image_path = Column(String, default="")
    title = Column(String, default="")
    notes = Column(String, default="")
    source_ref = Column(String, default="")

    day_schedule = relationship("DaySchedule", back_populates="slots")


class SheetSource(Base):
    __tablename__ = "sheet_sources"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String, nullable=False, default="google")
    worksheet_id = Column(String, nullable=False)
    row_id = Column(String, nullable=False)
    last_synced_at = Column(DateTime(timezone=True), server_default=func.now())
    hash = Column(String, default="")



