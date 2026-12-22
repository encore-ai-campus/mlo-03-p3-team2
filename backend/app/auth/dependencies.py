from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Connection

from app.auth.repository import UserRepository
from app.auth.schemas import UserResponse
from app.auth.service import AuthService
from app.core.config import Settings
from app.core.errors import AppError
from app.db.connection import get_connection

bearer = HTTPBearer(auto_error=False)


def get_auth_service(
    request: Request,
    connection: Annotated[Connection, Depends(get_connection, use_cache=False)],
) -> AuthService:
    return AuthService(
        UserRepository(connection), cast(Settings, request.app.state.settings)
    )


def get_bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials is None:
        raise AppError(401, "LOGIN_REQUIRED", "로그인이 필요합니다.")
    return credentials.credentials


def get_current_user(
    token: Annotated[str, Depends(get_bearer_token)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    return service.authenticate(token)


def require_admin(
    user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    if user.role != "admin":
        raise AppError(403, "ADMIN_REQUIRED", "관리자 권한이 필요합니다.")
    return user
