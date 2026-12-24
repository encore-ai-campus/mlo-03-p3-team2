import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from user.main import create_app

from .conftest import TEST_PASSWORD


@pytest.mark.usefixtures("app")
def test_user_app_login_and_routes(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/api/admin").status_code == 404
        login = client.post(
            "/api/login", json={"login_id": "existing", "password": TEST_PASSWORD}
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["role"] == "user"
