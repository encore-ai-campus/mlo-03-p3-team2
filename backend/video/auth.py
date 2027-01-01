from threading import Lock
from typing import Annotated

import httpx
from cachetools import TTLCache
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from video.errors import AppError


def optional_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
) -> int | None:
    if credentials is None:
        return None
    try:
        response = request.app.state.user_api.get(
            "me", headers={"Authorization": f"Bearer {credentials.credentials}"}
        )
        if response.status_code == 401:
            raise AppError(401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다.")
        response.raise_for_status()
        return response.json()["id"]
    except httpx.HTTPError as exc:
        raise AppError(
            503, "USER_UNAVAILABLE", "회원 정보를 확인할 수 없습니다."
        ) from exc


OptionalUser = Annotated[int | None, Depends(optional_user)]
recent_likes = TTLCache(maxsize=20000, ttl=1)
like_lock = Lock()


def current_user(route_key: str, user_id: OptionalUser) -> int:
    if user_id is None:
        raise AppError(401, "LOGIN_REQUIRED", "로그인이 필요합니다.")
    with like_lock:
        key = (route_key, user_id)
        if key in recent_likes:
            raise AppError(429, "LIKE_TOO_FAST", "1초 후 다시 눌러 주세요.")
        recent_likes[key] = True
    return user_id


CurrentUser = Annotated[int, Depends(current_user)]
