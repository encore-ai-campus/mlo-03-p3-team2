from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Connection

from app.db.connection import get_connection
from video import repository
from video.schemas import ReplayItem, ShortItem

router = APIRouter(prefix="/video", tags=["video"])
DB = Annotated[Connection, Depends(get_connection)]


@router.get("/replays", response_model=list[ReplayItem])
def list_replays(
    conn: DB,
    limit: int = 20,
    offset: int = 0,
    broadcast_id: int | None = None,
    status: str | None = None,
) -> list[ReplayItem]:
    return repository.list_replays(
        conn, limit=limit, offset=offset, broadcast_id=broadcast_id, status=status
    )


@router.get("/replays/{video_id}", response_model=ReplayItem)
def get_replay(video_id: int, conn: DB) -> ReplayItem:
    replay = repository.get_replay(conn, video_id)
    if replay is None:
        raise HTTPException(status_code=404, detail="다시보기 영상을 찾을 수 없습니다.")
    return replay


@router.get("/shorts", response_model=list[ShortItem])
def list_shorts(
    conn: DB,
    limit: int = 20,
    offset: int = 0,
    category: str | None = None,
    shuffle: bool = False,
    status: str | None = None,
) -> list[ShortItem]:
    return repository.list_shorts(
        conn,
        limit=limit,
        offset=offset,
        category=category,
        shuffle=shuffle,
        status=status,
    )


@router.get("/shorts/{short_id}", response_model=ShortItem)
def get_short(short_id: int, conn: DB) -> ShortItem:
    short = repository.get_short(conn, short_id)
    if short is None:
        raise HTTPException(status_code=404, detail="쇼츠 영상을 찾을 수 없습니다.")
    return short
