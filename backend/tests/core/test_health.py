from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("configured_color", "expected_color"),
    [("blue", "blue"), ("green", "green"), (None, "local")],
)
async def test_health_and_docs_show_deployment_color(
    configured_color: str | None,
    expected_color: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    if configured_color is None:
        monkeypatch.delenv("DEPLOYMENT_COLOR", raising=False)
    else:
        monkeypatch.setenv("DEPLOYMENT_COLOR", configured_color)

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        health = await client.get("/health")
        docs = await client.get("/docs")
        schema = await client.get("/openapi.json")

    assert health.status_code == 200
    assert health.json() == {"status": "ok", "deployment_color": expected_color}
    assert health.headers["cache-control"] == "no-store"
    assert docs.status_code == 200
    assert f"Live Commerce API [{expected_color}]" in docs.text
    assert schema.status_code == 200
    assert "get" in schema.json()["paths"]["/health"]
