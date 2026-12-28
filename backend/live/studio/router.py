from fastapi import APIRouter, Depends

from live.auth.dependencies import require_admin
from live.broadcast.repository import broadcasts
from live.broadcast.schemas import Broadcast
from live.db import Conn, require_writable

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
def start(route_key: str, conn: Conn) -> dict:
    return repository.start(conn, route_key)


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
def end(session_id: int, conn: Conn) -> dict:
    return repository.end(conn, session_id)
