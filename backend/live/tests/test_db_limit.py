import asyncio
import time
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.pool import QueuePool

from live.application import create_app
from live.config import Settings
from live.tests.conftest import load_sqlite

DETAIL = "/api/live/broadcasts/102"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def api(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(Settings(_env_file=None))
    async with app.router.lifespan_context(app):
        engine = create_engine(
            f"sqlite:///{tmp_path / 'live.db'}",
            poolclass=QueuePool,
            pool_size=15,
            max_overflow=0,
            pool_timeout=0.3,
        )
        app.state.database._engine = engine
        with engine.begin() as conn:
            load_sqlite(conn.connection.driver_connection)
        event.listen(engine, "before_cursor_execute", lambda *_: time.sleep(0.005))
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client


async def test_concurrent_requests(api: httpx.AsyncClient) -> None:
    async with asyncio.timeout(4):
        responses = await asyncio.gather(*(api.get(DETAIL) for _ in range(100)))
    assert all(response.status_code == 200 for response in responses)


async def test_errors_release_slots(api: httpx.AsyncClient) -> None:
    async with asyncio.timeout(4):
        for _ in range(11):
            assert (await api.get("/api/live/broadcasts/missing")).status_code == 404
        assert (await api.get(DETAIL)).status_code == 200
