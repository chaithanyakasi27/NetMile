# ════════════════════════════════════════════════════════════════
# Security helpers — JWT issue/verify and password hashing.
# ════════════════════════════════════════════════════════════════
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def sign_access_token(user_id: str, role: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_expires_minutes
    )
    payload = {"sub": user_id, "role": role, "email": email, "exp": expire}
    return jwt.encode(payload, settings.jwt_access_secret, algorithm=settings.jwt_algorithm)


def sign_refresh_token(user_id: str, token_version: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_expires_days)
    payload = {"sub": user_id, "tokenVersion": token_version, "exp": expire}
    return jwt.encode(payload, settings.jwt_refresh_secret, algorithm=settings.jwt_algorithm)


class TokenError(Exception):
    """Raised when a token is invalid or expired."""

    def __init__(self, message: str, expired: bool = False):
        super().__init__(message)
        self.expired = expired


def verify_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token, settings.jwt_access_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.ExpiredSignatureError:
        raise TokenError("Access token expired", expired=True)
    except JWTError:
        raise TokenError("Invalid access token")


def verify_refresh_token(token: str) -> dict:
    try:
        return jwt.decode(
            token, settings.jwt_refresh_secret, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        raise TokenError("Invalid or expired refresh token")
