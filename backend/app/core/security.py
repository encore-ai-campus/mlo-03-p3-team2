from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.core.config import Settings
from app.core.errors import AppError

PASSWORD_HASHER = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password, password_hash)
    except (UnknownHashError, ValueError):
        return False


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    # 존재하지 않는 아이디에도 비밀번호 검증 비용을 적용합니다.
    return hash_password("dummy-password-for-timing-only")


def signing_key(settings: Settings) -> str:
    if settings.auth_secret_key is None:
        raise AppError(503, "AUTH_NOT_CONFIGURED", "인증 서버 설정이 필요합니다.")
    return settings.auth_secret_key.get_secret_value()


def create_access_token(user_id: int, role: str, settings: Settings) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "iat": now,
            "exp": now + timedelta(minutes=settings.auth_token_expire_minutes),
            "iss": settings.auth_token_issuer,
            "aud": settings.auth_token_audience,
        },
        signing_key(settings),
        algorithm="HS256",
    )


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
