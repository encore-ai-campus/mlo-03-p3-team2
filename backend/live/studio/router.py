from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from live.auth.dependencies import require_admin
from live.broadcast.repository import broadcasts
from live.broadcast.schemas import Broadcast
from live.db import Conn, require_writable
from live.media.recording import disable_recording

from . import repository
from .schemas import Session, SessionUpdate

router = APIRouter(tags=["스튜디오"], prefix="/studio")


@router.get("/broadcasts", response_model=list[Broadcast])
def live(conn: Conn) -> list[dict]:
    return broadcasts(conn, kind="live")


@router.post(
    "/{route_key}/sessions/start",
    response_model=Session,
    status_code=201,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
def start(route_key: str, request: Request, conn: Conn) -> dict:
    session = repository.start(conn, route_key)
    # 송출한 뒤의 재연결은 MediaMTX 알림에서 처리한다.
    if session["stream_status"] == "idle" and not session["is_recording_enabled"]:
        disable_recording(request.app.state.media_api, route_key)
    return session


@router.patch(
    "/sessions/{session_id}",
    response_model=Session,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
def update(session_id: int, changes: SessionUpdate, conn: Conn) -> dict:
    return repository.update(conn, session_id, changes)


@router.post(
    "/sessions/{session_id}/end",
    response_model=Session,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
async def end(session_id: int, request: Request) -> dict:
    def save() -> dict:
        with request.app.state.database.connect() as conn:
            return repository.end(conn, session_id)

    session = await run_in_threadpool(save)
    room = request.app.state.rooms.get(session["broadcast_id"])
    if room is not None:
        async with room.lock:
            await room.send_all({"type": "ended"})
    return session
