from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Header, Path, Request
from fastapi.responses import JSONResponse

from admin.auth.router import CurrentAdmin
from admin.channels.schemas import Channel, ChannelInput, ChannelPatch
from admin.errors import AppError

router = APIRouter(prefix="/api/admin/channels", tags=["관리자 채널"])
ChannelId = Annotated[int, Path(ge=1, le=2**63 - 1)]


def get_user_api(request: Request) -> httpx.Client:
    return request.app.state.user_api


UserApi = Annotated[httpx.Client, Depends(get_user_api)]


def request_user(
    client: httpx.Client,
    method: str,
    path: str,
    authorization: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    try:
        response = client.request(
            method,
            path,
            headers={"Authorization": authorization},
            json=payload,
        )
    except httpx.HTTPError as exc:
        raise AppError(
            503, "USER_API_UNAVAILABLE", "채널 저장 서비스를 사용할 수 없습니다."
        ) from exc

    try:
        result = response.json()
    except ValueError as exc:
        raise AppError(
            502, "INVALID_USER_API_RESPONSE", "채널 서비스 응답을 확인할 수 없습니다."
        ) from exc

    if response.status_code >= 500:
        raise AppError(
            503, "USER_API_UNAVAILABLE", "채널 저장 서비스를 사용할 수 없습니다."
        )
    if response.status_code >= 400:
        return JSONResponse(
            status_code=response.status_code,
            content=result,
            headers={"Cache-Control": "no-store"},
        )
    return result


@router.get("", response_model=list[Channel])
def channels(
    _account: CurrentAdmin,
    authorization: Annotated[str, Header()],
    client: UserApi,
) -> Any:
    return request_user(client, "GET", "channels", authorization)


@router.post("", response_model=Channel, status_code=201)
def create_channel(
    payload: ChannelInput,
    _account: CurrentAdmin,
    authorization: Annotated[str, Header()],
    client: UserApi,
) -> Any:
    return request_user(
        client, "POST", "channels", authorization, payload.model_dump()
    )


@router.patch("/{channel_id}", response_model=Channel)
def update_channel(
    channel_id: ChannelId,
    payload: ChannelPatch,
    _account: CurrentAdmin,
    authorization: Annotated[str, Header()],
    client: UserApi,
) -> Any:
    return request_user(
        client,
        "PATCH",
        f"channels/{channel_id}",
        authorization,
        payload.model_dump(exclude_unset=True),
    )
