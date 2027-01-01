from fastapi import APIRouter, Query

from video.auth import CurrentUser, OptionalUser
from video.db import Conn, Cursor, Keyword, Limit

from . import repository
from .schemas import Asset, AssetCreate, AssetPage, Likes, ViewCount

router = APIRouter(tags=["영상"])


@router.get("/clips", response_model=AssetPage)
def clips(
    conn: Conn,
    after_id: Cursor = 0,
    limit: Limit = 20,
    category_id: int | None = None,
    q: Keyword | None = None,
    shuffle: bool = Query(default=False),
    live_first_limit: int = Query(default=3, ge=0, le=10),
) -> dict:
    return repository.assets(
        conn,
        "clip",
        after_id,
        limit,
        category_id,
        q,
        shuffle=shuffle,
        live_first_limit=live_first_limit,
    )


@router.get("/clips/{route_key}", response_model=Asset)
def clip_detail(route_key: str, conn: Conn) -> dict:
    return repository.detail(conn, "clip", route_key)


@router.get("/replays", response_model=AssetPage)
def replays(
    conn: Conn,
    after_id: Cursor = 0,
    limit: Limit = 20,
    category_id: int | None = None,
    q: Keyword | None = None,
) -> dict:
    return repository.assets(conn, "replay", after_id, limit, category_id, q)


@router.get("/replays/{route_key}", response_model=Asset)
def replay_detail(route_key: str, conn: Conn) -> dict:
    return repository.detail(conn, "replay", route_key)


@router.post("/replays/{route_key}/views", response_model=ViewCount)
def record_replay_view(route_key: str, conn: Conn) -> dict:
    return repository.increment_view_count(conn, "replay", route_key)


@router.get("/assets/{asset_id}", response_model=Asset)
def get_asset(asset_id: int, conn: Conn) -> dict:
    return repository.by_id(conn, asset_id)


@router.post("/assets", response_model=Asset, status_code=201)
def create_asset(asset: AssetCreate, conn: Conn) -> dict:
    return repository.create(conn, asset)


@router.get("/clips/{route_key}/likes", response_model=Likes)
def clip_likes(route_key: str, user_id: OptionalUser, conn: Conn) -> dict:
    return repository.likes(conn, "clip", route_key, user_id)


@router.post("/clips/{route_key}/likes", response_model=Likes)
def like_clip(route_key: str, user_id: CurrentUser, conn: Conn) -> dict:
    return repository.toggle_like(conn, "clip", route_key, user_id)


@router.get("/replays/{route_key}/likes", response_model=Likes)
def replay_likes(route_key: str, user_id: OptionalUser, conn: Conn) -> dict:
    return repository.likes(conn, "replay", route_key, user_id)


@router.post("/replays/{route_key}/likes", response_model=Likes)
def like_replay(route_key: str, user_id: CurrentUser, conn: Conn) -> dict:
    return repository.toggle_like(conn, "replay", route_key, user_id)
