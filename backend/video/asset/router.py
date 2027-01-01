from urllib.parse import quote

import httpx
from fastapi import APIRouter, Query, Request

from video.db import Conn, Cursor, Keyword, Limit

from . import repository
from .schemas import Asset, AssetCreate, AssetPage, ViewCount

router = APIRouter(tags=["영상"])


def with_likes(request: Request, result: dict) -> dict:
    items = result.get("items", [result])
    keys = {
        item["broadcast_key"]
        for item in items
        if item["ended_at"] and item["broadcast_key"]
    }

    def like_count(key: str) -> int:
        try:
            path = f"/broadcasts/{quote(key, safe='')}/likes"
            response = request.app.state.live_api.get(path)
            response.raise_for_status()
            return response.json()["like_count"]
        except httpx.HTTPError:
            return 0

    # 같은 방송에서 만든 영상은 한 번만 조회한다.
    pool = request.app.state.like_pool
    counts = dict(zip(keys, pool.map(like_count, keys), strict=True))
    for item in items:
        item["like_count"] = counts.get(item["broadcast_key"], 0)
    return result


@router.get("/clips", response_model=AssetPage)
def clips(
    request: Request,
    conn: Conn,
    after_id: Cursor = 0,
    limit: Limit = 20,
    category_id: int | None = None,
    q: Keyword | None = None,
    shuffle: bool = Query(default=False),
    live_first_limit: int = Query(default=3, ge=0, le=10),
) -> dict:
    result = repository.assets(
        conn,
        "clip",
        after_id,
        limit,
        category_id,
        q,
        shuffle=shuffle,
        live_first_limit=live_first_limit,
    )
    return with_likes(request, result)


@router.get("/clips/{route_key}", response_model=Asset)
def clip_detail(request: Request, route_key: str, conn: Conn) -> dict:
    return with_likes(request, repository.detail(conn, "clip", route_key))


@router.get("/replays", response_model=AssetPage)
def replays(
    request: Request,
    conn: Conn,
    after_id: Cursor = 0,
    limit: Limit = 20,
    category_id: int | None = None,
    q: Keyword | None = None,
) -> dict:
    result = repository.assets(conn, "replay", after_id, limit, category_id, q)
    return with_likes(request, result)


@router.get("/replays/{route_key}", response_model=Asset)
def replay_detail(request: Request, route_key: str, conn: Conn) -> dict:
    return with_likes(request, repository.detail(conn, "replay", route_key))


@router.post("/replays/{route_key}/views", response_model=ViewCount)
def record_replay_view(route_key: str, conn: Conn) -> dict:
    return repository.increment_view_count(conn, "replay", route_key)


@router.get("/assets/{asset_id}", response_model=Asset)
def get_asset(request: Request, asset_id: int, conn: Conn) -> dict:
    return with_likes(request, repository.by_id(conn, asset_id))


@router.post("/assets", response_model=Asset, status_code=201)
def create_asset(request: Request, asset: AssetCreate, conn: Conn) -> dict:
    return with_likes(request, repository.create(conn, asset))
