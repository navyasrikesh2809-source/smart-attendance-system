"""Password hashing and JWT helpers."""

from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

PASSWORDS = CryptContext(schemes=["bcrypt"], deprecated="auto")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return PASSWORDS.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a password against its bcrypt hash."""
    if len(password.encode("utf-8")) > 72:
        return False
    return PASSWORDS.verify(password, password_hash)


def create_access_token(subject: str, role: str) -> str:
    """Create a short-lived signed access token."""
    settings = get_settings()
    key = settings.secret_key.get_secret_value()
    if len(key) < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 characters")
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode(
        {"sub": subject, "role": role, "exp": expires}, key, algorithm=ALGORITHM
    )


def decode_access_token(token: str) -> dict[str, str] | None:
    """Decode a signed token, returning None when it is invalid or expired."""
    key = get_settings().secret_key.get_secret_value()
    if len(key) < 32:
        return None
    try:
        payload = jwt.decode(token, key, algorithms=[ALGORITHM])
    except JWTError:
        return None
    subject = payload.get("sub")
    role = payload.get("role")
    return {"sub": subject, "role": role} if subject and role else None
