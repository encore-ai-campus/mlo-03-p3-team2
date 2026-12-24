from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import Settings
from video.main import PORT, create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    app = create_app(
        Settings(
            _env_file=None,
            database_url=SecretStr(f"sqlite:///{(tmp_path / 'video.db').as_posix()}"),
        )
    )
    with app.state.database.get_engine().begin() as conn:
        for stmt in (
            """
            CREATE TABLE broadcast_catalog (
                id INTEGER PRIMARY KEY,
                broadcast_key TEXT NOT NULL,
                title TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE live_videos (
                id INTEGER PRIMARY KEY,
                broadcast_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                playback_type TEXT NOT NULL,
                status TEXT NOT NULL,
                playback_ref TEXT,
                thumbnail_url TEXT,
                published_at DATETIME,
                duration_ms INTEGER,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE short_videos (
                id INTEGER PRIMARY KEY,
                short_key TEXT NOT NULL UNIQUE,
                title TEXT,
                description TEXT,
                category TEXT,
                channel_name TEXT,
                video_url TEXT NOT NULL,
                thumbnail_url TEXT,
                duration_sec INTEGER,
                views INTEGER NOT NULL DEFAULT 0,
                likes INTEGER NOT NULL DEFAULT 0,
                tags_json TEXT,
                notice TEXT,
                product_name TEXT,
                product_price INTEGER,
                product_stock INTEGER,
                product_emoji TEXT,
                status TEXT NOT NULL DEFAULT 'published',
                published_at DATETIME,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            "INSERT INTO broadcast_catalog VALUES (1, 'steak', '스테이크 라이브')",
            (
                "INSERT INTO live_videos "
                "(id, broadcast_id, title, playback_type, status, playback_ref, duration_ms) "
                "VALUES "
                "(1, 1, '스테이크 다시보기', 'replay', 'published', '/media/replays/1.mp4', 180000), "
                "(2, 1, '진행중 라이브', 'live', 'active', '/live/1', NULL)"
            ),
            (
                "INSERT INTO short_videos "
                "(id, short_key, title, category, video_url, tags_json, status) "
                "VALUES "
                "(1, 'short-1', '스테이크 굽기', '고기', '/media/shorts/1.mp4', '[\"고기\", \"스테이크\"]', 'published'), "
                "(2, 'short-2', '파스타 면삶기', '면', '/media/shorts/2.mp4', '[\"파스타\"]', 'published')"
            ),
        ):
            conn.execute(text(stmt))
    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client


async def test_health_and_port(client: AsyncClient) -> None:
    assert PORT == 8200
    for path in ("/health", "/api/video/health"):
        res = await client.get(path)
        assert res.status_code == 200
        assert res.json() == {"status": "ok", "service": "video"}


async def test_list_and_get_replays(client: AsyncClient) -> None:
    res = await client.get("/api/video/replays")
    assert res.status_code == 200
    items = res.json()
    assert [item["id"] for item in items] == [1]
    assert items[0]["video_url"] == "/media/replays/1.mp4"

    detail = await client.get("/api/video/replays/1")
    assert detail.status_code == 200
    assert detail.json()["title"] == "스테이크 다시보기"

    missing = await client.get("/api/video/replays/2")
    assert missing.status_code == 404


async def test_list_and_get_shorts(client: AsyncClient) -> None:
    res = await client.get("/api/video/shorts", params={"category": "고기"})
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 1
    assert items[0]["tags"] == ["고기", "스테이크"]

    shuffled = await client.get(
        "/api/video/shorts", params={"shuffle": "true", "limit": 1}
    )
    assert shuffled.status_code == 200
    assert len(shuffled.json()) == 1

    detail = await client.get("/api/video/shorts/2")
    assert detail.status_code == 200
    assert detail.json()["short_key"] == "short-2"

    missing = await client.get("/api/video/shorts/999")
    assert missing.status_code == 404
