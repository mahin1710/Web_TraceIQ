import uuid

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.modules.auth.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(
            code="AUTHENTICATION_REQUIRED",
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return decode_access_token(credentials.credentials)


def get_current_user(
    payload: dict = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> User:
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppException(
            code="AUTHENTICATION_FAILED",
            message="User account is inactive or does not exist.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user


def get_current_session_id(payload: dict = Depends(get_token_payload)) -> uuid.UUID | None:
    sid = payload.get("sid")
    if not sid:
        return None
    try:
        return uuid.UUID(str(sid))
    except ValueError:
        return None


def require_verified_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_verified:
        raise AppException(
            code="EMAIL_NOT_VERIFIED",
            message="Please verify your email address before performing this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


def require_superadmin(user: User = Depends(get_current_user)) -> User:
    if not user.is_superadmin:
        raise AppException(
            code="FORBIDDEN",
            message="Administrator privileges required.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user
