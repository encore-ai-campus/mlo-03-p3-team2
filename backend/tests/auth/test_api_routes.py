import pytest
from httpx import AsyncClient

from .conftest import TEST_ADMIN_SIGNUP_KEY, TEST_PASSWORD

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("role", ["user", "admin"])
async def test_prefixed_signup_login_and_authorization(
    client: AsyncClient, role: str
) -> None:
    is_admin = role == "admin"
    signup_path = "/api/admin/signup" if is_admin else "/api/signup"
    login_path = "/api/admin" if is_admin else "/api/login"
    login_id = f"prefixed-{role}"
    origin = "http://localhost:5173"
    headers = {"Origin": origin}
    if is_admin:
        headers["X-Admin-Signup-Key"] = TEST_ADMIN_SIGNUP_KEY
    signup = await client.post(
        signup_path,
        json={
            "login_id": login_id,
            "password": TEST_PASSWORD,
            "email": f"{login_id}@example.com",
        },
        headers=headers,
    )
    assert signup.status_code == 201
    assert signup.json()["role"] == role
    login = await client.post(
        login_path,
        json={"login_id": login_id, "password": TEST_PASSWORD},
        headers={"Origin": origin},
    )
    assert login.status_code == 200
    assert login.headers["access-control-allow-origin"] == origin
    auth_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    me = await client.get("/api/me", headers=auth_headers)
    if is_admin:
        assert me.status_code == 401
    else:
        assert me.status_code == 200
        assert me.json()["id"] == signup.json()["id"]
    admin = await client.get("/api/admin/me", headers=auth_headers)
    assert admin.status_code == (200 if is_admin else 403)


async def test_prefixed_admin_signup_requires_key(client: AsyncClient) -> None:
    response = await client.post(
        "/api/admin/signup",
        json={
            "login_id": "forbidden-admin",
            "password": TEST_PASSWORD,
            "email": "new@example.com",
        },
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_SIGNUP_FORBIDDEN"
