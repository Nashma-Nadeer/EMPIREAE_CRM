from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken
from app.models.employee import Employee


def list_sessions(
    db: Session,
    employee_id: int,
) -> list[dict]:
    """List all active (non-revoked, non-expired) refresh token sessions for an employee."""
    now = datetime.now(timezone.utc)
    tokens = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.employee_id == employee_id,
            RefreshToken.is_revoked == False,  # noqa: E712
            RefreshToken.expires_at > now,
        )
        .all()
    )
    return [
        {
            "id": t.id,
            "ip_address": t.ip_address,
            "user_agent": t.user_agent,
            "created_at": t.created_at,
            "expires_at": t.expires_at,
        }
        for t in tokens
    ]


def revoke_session(
    db: Session,
    session_id: int,
    employee_id: int,
) -> bool:
    """Revoke a specific session belonging to an employee."""
    token = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.id == session_id,
            RefreshToken.employee_id == employee_id,
        )
        .first()
    )
    if not token or token.is_revoked:
        return False
    token.is_revoked = True
    token.revoked_at = datetime.now(timezone.utc)
    db.flush()
    return True
