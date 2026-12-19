import base64
import os
import secrets
from typing import Optional

import pyotp
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.employee import Employee
from app.models.mfa_backup_code import MfaBackupCode
from app.core.security import hash_password, verify_password


def _get_fernet() -> Fernet:
    return Fernet(settings.MFA_ENCRYPTION_KEY.encode())


def generate_mfa_secret() -> str:
    """Generate a new TOTP secret key."""
    return pyotp.random_base32()


def encrypt_mfa_secret(secret: str) -> str:
    """Encrypt an MFA secret for storage."""
    fernet = _get_fernet()
    return fernet.encrypt(secret.encode()).decode()


def decrypt_mfa_secret(encrypted_secret: str) -> str:
    """Decrypt a stored MFA secret."""
    fernet = _get_fernet()
    return fernet.decrypt(encrypted_secret.encode()).decode()


def get_totp_uri(
    employee: Employee,
    secret: str,
) -> str:
    """Generate the TOTP provisioning URI for QR code."""
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(
        name=employee.email,
        issuer_name=settings.MFA_ISSUER_NAME,
    )


def verify_totp_code(
    employee: Employee,
    code: str,
    db: Session,
) -> bool:
    """Verify a TOTP code against the employee's encrypted secret."""
    if not employee.mfa_enabled or not employee.mfa_secret_encrypted:
        return False

    try:
        secret = decrypt_mfa_secret(employee.mfa_secret_encrypted)
    except Exception:
        return False

    totp = pyotp.TOTP(secret)
    if totp.verify(code):
        return True

    # Check backup codes
    backup_codes = (
        db.query(MfaBackupCode)
        .filter(
            MfaBackupCode.employee_id == employee.id,
            MfaBackupCode.used_at.is_(None),
        )
        .all()
    )
    for bc in backup_codes:
        if verify_password(code, bc.code_hash):
            bc.used_at = datetime.utcnow()
            db.flush()
            return True

    return False


def generate_backup_codes(
    count: int = 8,
) -> list[tuple[str, str]]:
    """Generate backup codes. Returns list of (plain_code, hash)."""
    codes = []
    for _ in range(count):
        plain = secrets.token_hex(4)
        hashed = hash_password(plain)
        codes.append((plain, hashed))
    return codes


def setup_mfa(
    employee: Employee,
    db: Session,
    verification_code: str,
) -> dict:
    """
    Enable MFA for an employee after verifying a TOTP code.
    Requires successful MFA verification before enabling.
    """
    if not employee.mfa_secret_encrypted:
        raise ValueError("MFA secret not generated. Call generate_mfa_setup first.")

    # Verify the code before enabling
    if not verify_totp_code(employee, verification_code, db):
        raise ValueError("Invalid verification code. MFA not enabled.")

    employee.mfa_enabled = True
    db.flush()

    # Generate and store backup codes
    backup_codes = generate_backup_codes()
    for plain_code, code_hash in backup_codes:
        db.add(
            MfaBackupCode(
                employee_id=employee.id,
                code_hash=code_hash,
            )
        )
    db.commit()

    # Return plain backup codes only once
    return {
        "backup_codes": [plain for plain, _ in backup_codes],
    }


def disable_mfa(
    employee: Employee,
    db: Session,
) -> None:
    """Disable MFA and remove backup codes."""
    employee.mfa_enabled = False
    employee.mfa_secret_encrypted = None
    db.query(MfaBackupCode).filter(
        MfaBackupCode.employee_id == employee.id
    ).delete()
    db.commit()
