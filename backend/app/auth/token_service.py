from datetime import datetime, timedelta, timezone
from typing import Optional

import hashlib
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models.refresh_token import RefreshToken
from app.models.employee import Employee


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_refresh_token(
    db: Session,
    employee_id: int,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> str:
    """Create a refresh token, store its hash, and return the plaintext token."""
    import secrets

    plain_token = secrets.token_urlsafe(48)
    token_hash = hash_password(plain_token)
    token_sha256 = hashlib.sha256(plain_token.encode()).hexdigest()

    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    refresh_token = RefreshToken(
        employee_id=employee_id,
        token_hash=token_hash,
        token_sha256=token_sha256,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(refresh_token)
    db.flush()

    return plain_token


def verify_access_token(token: str) -> Optional[dict]:
    """Verify and decode an access token. Returns payload or None."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("type") != "access":
            return None
        return payload
    except JWTError:
        return None


def verify_refresh_token(
    db: Session,
    plain_token: str,
) -> Optional[RefreshToken]:
    """Verify a refresh token against its stored hash. Returns the token record or None."""
    # Fast SHA-256 lookup to narrow down candidates (only for tokens created after migration)
    token_sha256 = hashlib.sha256(plain_token.encode()).hexdigest()
    now = datetime.now(timezone.utc)

    token_record = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.token_sha256 == token_sha256,
            RefreshToken.expires_at > now,
            RefreshToken.is_revoked == False,  # noqa: E712
        )
        .first()
    )

    if token_record:
        # Verify with Argon2 to confirm
        if verify_password(plain_token, token_record.token_hash):
            return token_record
        return None

    # Fallback: scan unexpired, non-revoked tokens for tokens created before the SHA-256 migration
    tokens = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.token_sha256 == None,  # noqa: E711
            RefreshToken.expires_at > now,
            RefreshToken.is_revoked == False,  # noqa: E712
        )
        .all()
    )

    for token_record in tokens:
        if verify_password(plain_token, token_record.token_hash):
            return token_record

    return None


def revoke_refresh_token(
    db: Session,
    token_record: RefreshToken,
) -> None:
    """Revoke a refresh token."""
    token_record.is_revoked = True
    token_record.revoked_at = datetime.now(timezone.utc)
    db.flush()


def revoke_all_refresh_tokens(
    db: Session,
    employee_id: int,
) -> None:
    """Revoke all refresh tokens for an employee (session revocation)."""
    now = datetime.now(timezone.utc)
    db.query(RefreshToken).filter(
        RefreshToken.employee_id == employee_id,
        RefreshToken.is_revoked == False,  # noqa: E712
    ).update(
        {
            RefreshToken.is_revoked: True,
            RefreshToken.revoked_at: now,
        },
        synchronize_session=False,
    )
    db.flush()
