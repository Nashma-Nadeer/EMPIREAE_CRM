from cryptography.fernet import Fernet, InvalidToken
from app.core.config import settings


if not settings.FACE_ENCRYPTION_KEY:
    raise RuntimeError("FACE_ENCRYPTION_KEY is not configured.")

fernet = Fernet(
    settings.FACE_ENCRYPTION_KEY.encode()
)


def encrypt_embedding(embedding: bytes) -> bytes:
    return fernet.encrypt(embedding)


def decrypt_embedding(encrypted_embedding: bytes) -> bytes:
    try:
        return fernet.decrypt(encrypted_embedding)
    except InvalidToken:
        raise ValueError("Unable to decrypt biometric data.")