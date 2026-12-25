from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.errors import AppError
from user.auth.repository import UserRepository
from user.auth.schemas import UserResponse
from user.auth.service import AuthService
from user.db import Conn

bearer = HTTPBearer(auto_error=False)


def get_auth_service(request: Request, connection: Conn) -> AuthService:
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


CurrentUser = Annotated[UserResponse, Depends(get_current_user)]
