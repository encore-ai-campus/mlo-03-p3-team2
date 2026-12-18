from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("origin", "status"),
    [("http://localhost:5173", 200), ("https://untrusted.example", 400)],
)
async def test_cors_preflight(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, origin: str, status: int
) -> None:
    monkeypatch.chdir(tmp_path)
    app = create_app(Settings(cors_allowed_origins=["http://localhost:5173"]))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.options(
            "/api/admin/signup",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,authorization,x-admin-signup-key",
            },
        )
    assert response.status_code == status
    assert "access-control-allow-credentials" not in response.headers
    if status == 200:
        assert response.headers["access-control-allow-origin"] == origin
        assert (
            "x-admin-signup-key"
            in response.headers["access-control-allow-headers"].lower()
        )
    else:
        assert "access-control-allow-origin" not in response.headers


def test_cors_origins_loaded_from_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["https://frontend.example"]')
    assert Settings().cors_allowed_origins == ["https://frontend.example"]
