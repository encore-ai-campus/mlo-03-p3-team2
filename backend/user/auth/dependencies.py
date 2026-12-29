from typing import Annotated, cast

import httpx
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from user.auth.repository import UserRepository
from user.auth.schemas import UserResponse
from user.auth.service import AuthService
from user.config import Settings
from user.db import Conn
from user.errors import AppError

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


def require_admin(
    request: Request, token: Annotated[str, Depends(get_bearer_token)]
) -> None:
    try:
        response = request.app.state.admin_api.get(
            "me", headers={"Authorization": f"Bearer {token}"}
        )
        if response.status_code == 401:
            raise AppError(401, "INVALID_TOKEN", "관리자 로그인이 필요합니다.")
        if response.status_code == 403:
            raise AppError(403, "ADMIN_REQUIRED", "관리자 권한이 필요합니다.")
        response.raise_for_status()
        account = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise AppError(
            503, "ADMIN_UNAVAILABLE", "관리자 권한을 확인할 수 없습니다."
        ) from exc
    if (
        not isinstance(account, dict)
        or account.get("role") != "admin"
        or account.get("is_active") is not True
    ):
        raise AppError(403, "ADMIN_REQUIRED", "관리자 권한이 필요합니다.")
