from secrets import compare_digest
from typing import Annotated, cast

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Connection

from app.auth.repository import UserRepository
from app.auth.schemas import UserResponse
from app.auth.service import AuthService
from app.core.config import Settings
from app.core.errors import AppError
from app.db.connection import get_connection

bearer = HTTPBearer(auto_error=False)
admin_signup_header = APIKeyHeader(
    name="X-Admin-Signup-Key",
    scheme_name="AdminSignupKey",
    description="관리자 가입 전용 키이며 JWT 서명키와 별도로 설정합니다.",
    auto_error=False,
)


def require_admin_signup_key(
    request: Request,
    signup_key: Annotated[str | None, Security(admin_signup_header)],
) -> None:
    settings = cast(Settings, request.app.state.settings)
    if settings.admin_signup_key is None:
        raise AppError(
            503, "ADMIN_SIGNUP_DISABLED", "관리자 회원가입이 설정되지 않았습니다."
        )
    expected_key = settings.admin_signup_key.get_secret_value()
    if signup_key is None or not compare_digest(
        signup_key.encode("utf-8"), expected_key.encode("utf-8")
    ):
        raise AppError(403, "ADMIN_SIGNUP_FORBIDDEN", "관리자 가입키를 확인해 주세요.")


def get_auth_service(
    request: Request, connection: Annotated[Connection, Depends(get_connection)]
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
