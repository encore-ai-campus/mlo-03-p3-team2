from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response, status

from app.auth.dependencies import require_admin
from app.auth.schemas import ErrorResponse
from app.live.broadcast_service import LiveBroadcastRegistry
from app.live.schemas import (
    LiveBroadcastCreate,
    LiveBroadcastCreated,
    LiveBroadcastItem,
    LiveBroadcastList,
)
from app.live.signaling_service import MarketSignaling

router = APIRouter(tags=["라이브 방송"])


def get_live_broadcasts(request: Request) -> LiveBroadcastRegistry:
    return cast(LiveBroadcastRegistry, request.app.state.live_broadcasts)


Broadcasts = Annotated[LiveBroadcastRegistry, Depends(get_live_broadcasts)]


# 시그널링과 같은 메모리 상태를 다루므로 이벤트 루프에서 실행합니다.
@router.post(
    "/live/broadcasts",
    response_model=LiveBroadcastCreated,
    status_code=status.HTTP_201_CREATED,
    summary="새 라이브 방송 생성",
    description=(
        "관리자가 송출할 방송의 번호와 송출 키를 발급합니다. "
        "시그널링에 송출자로 접속해야 목록에 표시되고, 접속이 끊기면 삭제됩니다."
    ),
    dependencies=[Depends(require_admin)],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 422, 503)},
)
async def create_live_broadcast(
    payload: LiveBroadcastCreate, response: Response, broadcasts: Broadcasts
) -> LiveBroadcastCreated:
    response.headers["Cache-Control"] = "no-store"
    broadcast = broadcasts.create(payload.title)
    return LiveBroadcastCreated(
        id=broadcast.id, title=broadcast.title, publisher_key=broadcast.publisher_key
    )


@router.get(
    "/live/broadcasts",
    response_model=LiveBroadcastList,
    summary="송출 중인 라이브 방송 목록",
)
async def list_live_broadcasts(
    request: Request, response: Response, broadcasts: Broadcasts
) -> LiveBroadcastList:
    response.headers["Cache-Control"] = "no-store"
    rooms = cast(dict[int, MarketSignaling], request.app.state.studio_rooms)
    return LiveBroadcastList(
        items=[
            LiveBroadcastItem(
                id=broadcast.id,
                title=broadcast.title,
                started_at=broadcast.started_at,
                viewer_count=rooms[broadcast.id].count_viewers(),
            )
            for broadcast in broadcasts.list_live()
            if broadcast.started_at is not None
        ]
    )
