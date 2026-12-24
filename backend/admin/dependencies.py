from secrets import compare_digest
from typing import Annotated, cast

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader

from app.core.config import Settings
from app.core.errors import AppError
from user.auth.dependencies import get_current_user
from user.auth.schemas import UserResponse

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


def require_admin(
    user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    if user.role != "admin":
        raise AppError(403, "ADMIN_REQUIRED", "관리자 권한이 필요합니다.")
    return user
