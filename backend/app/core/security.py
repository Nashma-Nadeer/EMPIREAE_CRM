from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

# Create password hasher
password_hasher = PasswordHasher()


# Hash a password
def hash_password(password: str) -> str:
    return password_hasher.hash(password)


# Verify a password
def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    try:
        return password_hasher.verify(
            hashed_password,
            plain_password
        )

    except (VerifyMismatchError, VerificationError):
        return False