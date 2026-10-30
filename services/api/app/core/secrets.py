"""Encrypts secrets we must read back (a clinic's mail password) before they reach the database."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.errors import AppError

# Local and test only: the same key everywhere, so it protects nothing. Real environments set one.
_DEV_KEY = base64.urlsafe_b64encode(hashlib.sha256(b"ai-receptionist-dev-only").digest())


class UnreadableSecret(Exception):
    """The stored value cannot be decrypted (the key changed or the data is damaged)."""


def _fernet() -> Fernet:
    settings = get_settings()
    configured = settings.secrets_encryption_key
    key = configured.get_secret_value() if configured else ""
    if key:  # compose passes an empty value when none is configured
        return Fernet(key.encode())
    if settings.environment in ("local", "test"):
        return Fernet(_DEV_KEY)
    raise AppError(
        503,
        "encryption_not_configured",
        "Saving mail passwords is not available until the server has an encryption key.",
    )


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise UnreadableSecret from exc
