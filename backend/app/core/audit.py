from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.database import get_db
from app.models.audit_log import AuditLog


def redact_sensitive(data: dict) -> dict:
    """Remove sensitive fields from audit log data."""
    sensitive_keys = {
        "password", "password_hash", "token", "refresh_token",
        "access_token", "mfa_secret", "mfa_secret_encrypted",
        "face_embedding", "backup_code", "authorization",
    }
    redacted = {}
    for key, value in data.items():
        if key.lower() in sensitive_keys:
            redacted[key] = "[REDACTED]"
        elif isinstance(value, dict):
            redacted[key] = redact_sensitive(value)
        else:
            redacted[key] = value
    return redacted


def write_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    employee_id: Optional[int] = None,
    old_values: Optional[dict] = None,
    new_values: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Write an audit log entry with sensitive data redacted."""
    audit_entry = AuditLog(
        employee_id=employee_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        old_values=redact_sensitive(old_values) if old_values else None,
        new_values=redact_sensitive(new_values) if new_values else None,
        ip_address=ip_address,
    )
    db.add(audit_entry)
    db.flush()
    return audit_entry
