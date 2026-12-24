from collections.abc import Iterator
from secrets import compare_digest
from typing import Annotated, cast

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import Connection

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import read_access_token
from app.db.connection import Database
from user.auth.dependencies import get_bearer_token
from user.auth.repository import UserRepository
from user.auth.schemas import UserResponse
from user.auth.service import AuthService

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


def get_admin_connection(request: Request) -> Iterator[Connection]:
    database = cast(
        Database,
        getattr(request.app.state, "admin_database", request.app.state.database),
    )
    with database.connect() as connection:
        yield connection


def get_admin_auth_service(
    request: Request,
    connection: Annotated[Connection, Depends(get_admin_connection)],
) -> AuthService:
    settings = cast(Settings, request.app.state.settings)
    return AuthService(UserRepository(connection, "admin_accounts"), settings)


def require_admin(
    token: Annotated[str, Depends(get_bearer_token)],
    service: Annotated[AuthService, Depends(get_admin_auth_service)],
) -> UserResponse:
    _, token_role = read_access_token(token, service.settings)
    if token_role != "admin":
        raise AppError(403, "ADMIN_REQUIRED", "관리자 권한이 필요합니다.")
    user = service.authenticate(token)
    if user.role != "admin":
        raise AppError(403, "ADMIN_REQUIRED", "관리자 권한이 필요합니다.")
    return user
