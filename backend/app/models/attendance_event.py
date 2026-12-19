from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Float,
    Boolean,
    ForeignKey,
    Text,
    func
)
from sqlalchemy.orm import relationship

from app.database.database import Base


class AttendanceEvent(Base):

    __tablename__ = "attendance_events"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    employee_id = Column(
        Integer,
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    attendance_record_id = Column(
        Integer,
        ForeignKey("attendance_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    event_type = Column(
        String(50),
        nullable=False
    )

    event_time = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    latitude = Column(
        Float,
        nullable=True
    )

    longitude = Column(
        Float,
        nullable=True
    )

    location_accuracy = Column(
        Float,
        nullable=True
    )

    face_verified = Column(
        Boolean,
        default=False,
        nullable=False
    )

    gps_verified = Column(
        Boolean,
        default=False,
        nullable=False
    )

    verification_status = Column(
        String(30),
        nullable=False
    )

    failure_reason = Column(
        Text,
        nullable=True
    )

    employee = relationship("Employee")

    attendance_record = relationship("AttendanceRecord")