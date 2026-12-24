import pytest
from fastapi.testclient import TestClient

from admin.main import create_app
from app.core.config import Settings

from .conftest import TEST_ADMIN_SIGNUP_KEY, TEST_PASSWORD


@pytest.mark.usefixtures("app")
def test_standalone_admin_app(settings: Settings) -> None:
    payload = {
        "login_id": "standalone-admin",
        "email": "standalone-admin@example.com",
        "password": TEST_PASSWORD,
    }
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/api/login", json=payload).status_code == 404
        assert client.post("/api/admin/signup", json=payload).status_code == 403
        signup = client.post(
            "/api/admin/signup",
            json=payload,
            headers={"X-Admin-Signup-Key": TEST_ADMIN_SIGNUP_KEY},
        )
        assert signup.status_code == 201
        login = client.post(
            "/api/admin",
            json={"login_id": payload["login_id"], "password": TEST_PASSWORD},
        )
        assert login.status_code == 200
        assert client.get("/api/admin/me").status_code == 401
        me = client.get(
            "/api/admin/me",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["id"] == signup.json()["id"]
