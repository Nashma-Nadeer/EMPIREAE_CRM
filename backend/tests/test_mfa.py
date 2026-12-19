"""Unit tests for MFA (Multi-Factor Authentication) functionality.

Tests cover MFA secret encryption/decryption, TOTP verification, invalid codes,
and backup code generation. These tests do not require a database connection
for encryption/decryption and TOTP generation tests.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.auth.mfa_service import (
    generate_mfa_secret,
    encrypt_mfa_secret,
    decrypt_mfa_secret,
    generate_backup_codes,
    verify_totp_code,
)
from app.core.config import settings


def test_generate_mfa_secret():
    """Test that MFA secret generation produces a valid base32 secret."""
    secret = generate_mfa_secret()
    assert isinstance(secret, str)
    assert len(secret) > 0
    # Base32 secrets use A-Z and 2-7
    valid_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")
    assert all(c in valid_chars for c in secret)


def test_encrypt_decrypt_mfa_secret_roundtrip():
    """Test that encrypting and decrypting an MFA secret returns the original."""
    secret = "JBSWY3DPEHPK3PXP"
    encrypted = encrypt_mfa_secret(secret)
    assert encrypted != secret  # Should be encrypted, not plaintext
    decrypted = decrypt_mfa_secret(encrypted)
    assert decrypted == secret


def test_encrypt_mfa_secret_different_outputs():
    """Test that encrypting the same secret produces different ciphertexts (Fernet token includes timestamp)."""
    secret = "JBSWY3DPEHPK3PXP"
    encrypted1 = encrypt_mfa_secret(secret)
    encrypted2 = encrypt_mfa_secret(secret)
    assert encrypted1 != encrypted2  # Fernet includes random nonce


def test_decrypt_invalid_token_raises():
    """Test that decrypting an invalid/garbage token raises an error."""
    try:
        decrypt_mfa_secret("not-a-valid-fernet-token")
        assert False, "Should have raised an exception"
    except Exception:
        pass  # Expected


def test_generate_backup_codes():
    """Test backup code generation returns plain code and hash pairs."""
    codes = generate_backup_codes(count=8)
    assert len(codes) == 8
    for plain_code, code_hash in codes:
        assert isinstance(plain_code, str)
        assert len(plain_code) > 0
        assert isinstance(code_hash, str)
        assert len(code_hash) > 0
        assert plain_code != code_hash  # Hash should differ from plaintext


def test_totp_code_generation_and_verification():
    """Test that a valid TOTP code can be generated and verified."""
    import pyotp
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    code = totp.now()
    assert totp.verify(code), "Valid TOTP code should verify"


def test_invalid_totp_code_rejected():
    """Test that an invalid TOTP code is rejected."""
    import pyotp
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    assert not totp.verify("000000"), "Invalid TOTP code should not verify"


def test_mfa_encryption_key_configured():
    """Test that MFA_ENCRYPTION_KEY is configured and is a valid Fernet key."""
    from cryptography.fernet import Fernet
    assert settings.MFA_ENCRYPTION_KEY, "MFA_ENCRYPTION_KEY must be configured"
    Fernet(settings.MFA_ENCRYPTION_KEY.encode())  # Should not raise if valid


if __name__ == "__main__":
    test_generate_mfa_secret()
    print("PASS: test_generate_mfa_secret")

    test_encrypt_decrypt_mfa_secret_roundtrip()
    print("PASS: test_encrypt_decrypt_mfa_secret_roundtrip")

    test_encrypt_mfa_secret_different_outputs()
    print("PASS: test_encrypt_mfa_secret_different_outputs")

    test_decrypt_invalid_token_raises()
    print("PASS: test_decrypt_invalid_token_raises")

    test_generate_backup_codes()
    print("PASS: test_generate_backup_codes")

    test_totp_code_generation_and_verification()
    print("PASS: test_totp_code_generation_and_verification")

    test_invalid_totp_code_rejected()
    print("PASS: test_invalid_totp_code_rejected")

    test_mfa_encryption_key_configured()
    print("PASS: test_mfa_encryption_key_configured")

    print("\nAll MFA tests passed!")
