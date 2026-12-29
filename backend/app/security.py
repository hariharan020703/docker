import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


def verify_password(candidate: str) -> bool:
    return secrets.compare_digest(candidate.encode(), get_settings().staff_password.encode())


def create_access_token() -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {"sub": "staff", "iat": now, "exp": now + timedelta(minutes=settings.jwt_expire_minutes)}
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def require_staff(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Please sign in again", {"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(
            credentials.credentials,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized from None
    if claims["sub"] != "staff":
        raise unauthorized
