from typing import Annotated, NamedTuple

import httpx
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from starlette.datastructures import State

from live.config import Settings
from live.errors import AppError


def signing_key(settings: Settings) -> str:
    if settings.auth_secret_key is None:
        raise AppError(503, "AUTH_NOT_CONFIGURED", "인증 서버 설정이 필요합니다.")
    return settings.auth_secret_key.get_secret_value()


def read_access_token(token: str, settings: Settings) -> tuple[int, str]:
    key = signing_key(settings)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["HS256"],
            issuer=settings.auth_token_issuer,
            audience=settings.auth_token_audience,
            options={"require": ["sub", "role", "iat", "exp", "iss", "aud"]},
        )
        subject = claims["sub"]
        role = claims["role"]
        if (
            not isinstance(subject, str)
            or not subject.isascii()
            or not subject.isdecimal()
        ):
            raise ValueError("잘못된 사용자 번호")
        user_id = int(subject)
        if (
            user_id <= 0
            or user_id > 9223372036854775807
            or not isinstance(role, str)
            or role not in ("user", "admin")
        ):
            raise ValueError("잘못된 인증 정보")
        return user_id, role
    except (InvalidTokenError, ValueError, TypeError) as exc:
        raise AppError(
            401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다."
        ) from exc


class Member(NamedTuple):
    id: int
    login_id: str


def authenticate(state: State, token: str) -> Member:
    user_id, role = read_access_token(token, state.settings)
    # 회원 원본은 User에 두고 기존 /me로 활성 상태와 표시명을 확인한다.
    try:
        response = state.user_api.get(
            "me", headers={"Authorization": f"Bearer {token}"}
        )
        if response.status_code == 401:
            raise AppError(401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다.")
        response.raise_for_status()
        user = response.json()
        if user["id"] != user_id or not user["is_active"] or user["role"] != role:
            raise AppError(401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다.")
        return Member(user_id, user["login_id"])
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise AppError(
            503, "USER_UNAVAILABLE", "회원 정보를 확인할 수 없습니다."
        ) from exc


Credentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
]


def get_current_user(request: Request, credentials: Credentials) -> Member:
    if credentials is None:
        raise AppError(401, "LOGIN_REQUIRED", "로그인이 필요합니다.")
    return authenticate(request.app.state, credentials.credentials)


CurrentUser = Annotated[Member, Depends(get_current_user)]


def get_optional_user(request: Request, credentials: Credentials) -> Member | None:
    return get_current_user(request, credentials) if credentials else None


OptionalUser = Annotated[Member | None, Depends(get_optional_user)]


def require_admin(request: Request, credentials: Credentials) -> None:
    if credentials is None:
        raise AppError(401, "LOGIN_REQUIRED", "관리자 로그인이 필요합니다.")
    # 관리자 토큰과 활성 상태는 Admin의 /me가 확인한다.
    try:
        response = request.app.state.admin_api.get(
            "me", headers={"Authorization": f"Bearer {credentials.credentials}"}
        )
        if response.status_code in (401, 403):
            raise AppError(
                401, "INVALID_TOKEN", "유효한 관리자 로그인 정보가 필요합니다."
            )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError(
            503, "ADMIN_UNAVAILABLE", "관리자 정보를 확인할 수 없습니다."
        ) from exc
