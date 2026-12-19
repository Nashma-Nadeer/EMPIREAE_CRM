from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    DateTime,
    Float,
    ForeignKey,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import relationship

from app.database.database import Base


class AttendanceRecord(Base):

    __tablename__ = "attendance_records"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "attendance_date",
            name="uq_employee_attendance_date"
        ),
    )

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

    attendance_date = Column(
        Date,
        nullable=False,
        index=True
    )

    check_in_time = Column(
        DateTime(timezone=True),
        nullable=True
    )

    check_out_time = Column(
        DateTime(timezone=True),
        nullable=True
    )

    check_in_latitude = Column(
        Float,
        nullable=True
    )

    check_in_longitude = Column(
        Float,
        nullable=True
    )

    check_out_latitude = Column(
        Float,
        nullable=True
    )

    check_out_longitude = Column(
        Float,
        nullable=True
    )

    work_mode = Column(
        String(30),
        default="office",
        nullable=False
    )

    attendance_status = Column(
        String(30),
        default="present",
        nullable=False
    )

    total_work_minutes = Column(
        Integer,
        default=0,
        nullable=False
    )

    verification_method = Column(
        String(50),
        default="face_recognition",
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    employee = relationship("Employee")