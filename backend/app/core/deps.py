# ════════════════════════════════════════════════════════════════
# Auth dependencies — FastAPI's equivalent of Express middleware.
# Use as: current_user: CurrentUser = Depends(require_auth)
#         Depends(require_role("carrier", "admin"))
# ════════════════════════════════════════════════════════════════
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer

from app.core.security import TokenError, verify_access_token

# auto_error=False so we can produce our own consistent error shape
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


@dataclass
class CurrentUser:
    id: str
    role: str
    email: str


async def require_auth(token: str | None = Depends(oauth2_scheme)) -> CurrentUser:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    try:
        payload = verify_access_token(token)
    except TokenError as exc:
        if exc.expired:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "Access token expired", "code": "TOKEN_EXPIRED"},
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token")

    return CurrentUser(id=payload["sub"], role=payload["role"], email=payload["email"])


async def optional_auth(request: Request, token: str | None = Depends(oauth2_scheme)) -> CurrentUser | None:
    if not token:
        return None
    try:
        payload = verify_access_token(token)
        return CurrentUser(id=payload["sub"], role=payload["role"], email=payload["email"])
    except TokenError:
        return None


def require_role(*allowed_roles: str):
    async def _checker(current_user: CurrentUser = Depends(require_auth)) -> CurrentUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {' or '.join(allowed_roles)}",
            )
        return current_user

    return _checker
