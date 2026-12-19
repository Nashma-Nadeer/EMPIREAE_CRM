"""Unit tests for Module 01: Authentication and Employee Management security components.

These tests do not require a database connection. Integration tests requiring
PostgreSQL should be added separately.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.security import hash_password, verify_password
from app.core.audit import redact_sensitive


def test_argon2_hash_and_verify():
    """Test that argon2 password hashing and verification works."""
    password = "SecurePassword123!"
    hashed = hash_password(password)

    # Hashed password should differ from plaintext
    assert hashed != password
    assert len(hashed) > 0

    # Correct password verifies
    assert verify_password(password, hashed) is True

    # Wrong password fails
    assert verify_password("WrongPassword123!", hashed) is False


def test_argon2_different_hashes_same_password():
    """Test that argon2 produces different hashes for the same password (salt)."""
    password = "SecurePassword123!"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    assert hash1 != hash2  # Different salts


def test_redact_sensitive_removes_passwords():
    """Test that audit redaction removes password fields."""
    data = {
        "username": "john",
        "password": "secret123",
        "password_hash": "$argon2id$...",
        "email": "john@example.com",
        "token": "abc123",
        "refresh_token": "refresh456",
        "mfa_secret": "JBSWY3DPEHPK3PXP",
        "nested": {
            "password": "hidden",
            "safe_field": "visible",
        },
    }

    redacted = redact_sensitive(data)

    assert redacted["username"] == "john"
    assert redacted["password"] == "[REDACTED]"
    assert redacted["password_hash"] == "[REDACTED]"
    assert redacted["email"] == "john@example.com"
    assert redacted["token"] == "[REDACTED]"
    assert redacted["refresh_token"] == "[REDACTED]"
    assert redacted["mfa_secret"] == "[REDACTED]"
    assert redacted["nested"]["password"] == "[REDACTED]"
    assert redacted["nested"]["safe_field"] == "visible"


def test_redact_sensitive_case_insensitive():
    """Test that redaction is case-insensitive for sensitive keys."""
    data = {"PASSWORD": "secret", "Token": "abc", "Refresh_Token": "def"}
    redacted = redact_sensitive(data)
    assert redacted["PASSWORD"] == "[REDACTED]"
    assert redacted["Token"] == "[REDACTED]"
    assert redacted["Refresh_Token"] == "[REDACTED]"


if __name__ == "__main__":
    test_argon2_hash_and_verify()
    print("PASS: test_argon2_hash_and_verify")

    test_argon2_different_hashes_same_password()
    print("PASS: test_argon2_different_hashes_same_password")

    test_redact_sensitive_removes_passwords()
    print("PASS: test_redact_sensitive_removes_passwords")

    test_redact_sensitive_case_insensitive()
    print("PASS: test_redact_sensitive_case_insensitive")

    print("\nAll unit tests passed!")
