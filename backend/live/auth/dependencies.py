from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import text

from live.config import Settings
from live.db import Database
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


def authenticate(db: Database, token: str) -> int:
    user_id, role = read_access_token(token, db.settings)
    with db.connect() as conn:
        row = conn.execute(
            text("SELECT role, is_active FROM users WHERE id = :id"), {"id": user_id}
        ).first()
    if row is None or not row.is_active or row.role != role:
        raise AppError(401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다.")
    return user_id


def get_current_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
) -> int:
    if credentials is None:
        raise AppError(401, "LOGIN_REQUIRED", "로그인이 필요합니다.")
    return authenticate(request.app.state.database, credentials.credentials)


CurrentUser = Annotated[int, Depends(get_current_user)]
