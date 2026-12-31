from fastapi import APIRouter, Depends, Request

from live.db import require_writable
from live.errors import AppError
from live.studio import repository

from .recording import disable_recording


def require_local(request: Request) -> None:
    # MediaMTX는 Live와 같은 VM에서 호출한다.
    if request.client is None or request.client.host != "127.0.0.1":
        raise AppError(403, "LOCAL_ONLY", "같은 서버에서만 호출할 수 있습니다.")


router = APIRouter(
    prefix="/api/internal/media",
    include_in_schema=False,
    dependencies=[Depends(require_local), Depends(require_writable)],
)


@router.post("/online", status_code=204)
def online(route_key: str, request: Request) -> None:
    # MediaMTX는 경로 전체(media/{route_key})를 보낸다.
    route_key = route_key.removeprefix("media/")
    # 녹화를 끄지 못해도 방송 시작은 저장한다. MediaMTX가 알림을 다시 보낸다.
    with request.app.state.database.connect() as conn:
        room = repository.publish(conn, route_key)
    if not room["is_recording_enabled"]:
        disable_recording(request.app.state.media_api, route_key)


@router.post("/thumbnail", status_code=204)
def thumbnail(route_key: str, request: Request) -> None:
    with request.app.state.database.connect() as conn:
        repository.save_thumbnail(conn, route_key)
