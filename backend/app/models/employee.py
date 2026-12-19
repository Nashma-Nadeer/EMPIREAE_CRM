from datetime import datetime, date

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Integer,
    String,
    ForeignKey,
    func
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.database import Base


class Employee(Base):

    __tablename__ = "employees"

    # Primary key
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    # Employee information
    employee_id: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        index=True
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    # Authentication
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # Employment information
    department: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    designation: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    date_of_joining: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    employment_status: Mapped[str] = mapped_column(
        String(30),
        default="active",
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    # Reporting manager (self-referential)
    reporting_manager_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("employees.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    # Profile photo
    profile_photo_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # MFA
    mfa_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    mfa_secret_encrypted: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # Password reset
    password_reset_token_hash: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        index=True
    )
    password_reset_expires: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Email verification
    email_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Failed login tracking
    failed_login_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    roles = relationship(
        "Role",
        secondary="employee_roles",
        back_populates="employees"
    )

    reporting_manager = relationship(
        "Employee",
        remote_side=[id],
        backref="reports"
    )