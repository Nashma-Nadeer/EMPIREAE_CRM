from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, func
from sqlalchemy.sql.sqltypes import BigInteger

from app.database.database import Base


class FailedLogin(Base):

    __tablename__ = "failed_logins"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, index=True)
    ip_address = Column(String(45), nullable=True, index=True)
    attempt_count = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
