from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize("configured_color", ["blue", "green", None])
async def test_jenkins_endpoint(
    configured_color: str | None,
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
        response = await client.get("/api/jenkins-test")
        schema = await client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "젠킨스 SCM 자동 배포 테스트 성공",
        "deployment_color": configured_color or "local",
    }
    assert response.headers["cache-control"] == "no-store"
    assert schema.status_code == 200
    assert "get" in schema.json()["paths"]["/api/jenkins-test"]
