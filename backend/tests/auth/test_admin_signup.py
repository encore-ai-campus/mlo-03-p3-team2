from typing import cast

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text

from admin import create_admin
from app.core.config import Settings
from app.core.security import verify_password
from app.db.connection import Database

from .conftest import TEST_ADMIN_SIGNUP_KEY, TEST_PASSWORD

pytestmark = pytest.mark.anyio


def signup_body() -> dict[str, str]:
    return {
        "login_id": "new-admin",
        "password": TEST_PASSWORD,
        "email": "new-admin@example.com",
    }


@pytest.mark.parametrize("seed_users", [False])
async def test_first_admin_signup_and_login(client: AsyncClient, app: FastAPI) -> None:
    with cast(Database, app.state.database).connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM admin_accounts")).scalar_one()
            == 0
        )
    response = await client.post(
        "/admin/signup",
        json=signup_body(),
        headers={"X-Admin-Signup-Key": TEST_ADMIN_SIGNUP_KEY},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "admin"
    assert response.headers["cache-control"] == "no-store"
    assert "password" not in response.text
    assert TEST_ADMIN_SIGNUP_KEY not in response.text
    with cast(Database, app.state.database).connect() as connection:
        stored_hash = connection.execute(
            text("SELECT password_hash FROM admin_accounts WHERE login_id = :login_id"),
            {"login_id": "new-admin"},
        ).scalar_one()
    assert verify_password(TEST_PASSWORD, stored_hash)
    login_body = {"login_id": "new-admin", "password": TEST_PASSWORD}
    admin_login = await client.post("/admin", json=login_body)
    assert admin_login.status_code == 200
    admin_me = await client.get(
        "/admin/me",
        headers={"Authorization": f"Bearer {admin_login.json()['access_token']}"},
    )
    assert admin_me.status_code == 200
    user_login = await client.post("/login", json=login_body)
    assert user_login.status_code == 401


@pytest.mark.parametrize("seed_users", [False])
async def test_create_admin_command_can_seed_login(
    client: AsyncClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(create_admin, "Settings", lambda: settings)
    monkeypatch.setattr(create_admin, "getpass", lambda prompt: TEST_PASSWORD)
    monkeypatch.setattr(
        "sys.argv", ["create_admin", "cli-admin", "cli-admin@example.com"]
    )

    create_admin.main()
    response = await client.post(
        "/api/admin", json={"login_id": "cli-admin", "password": TEST_PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"


@pytest.mark.parametrize("key", [None, "", "wrong-key"])
async def test_missing_or_wrong_admin_signup_key_rejected(
    client: AsyncClient, app: FastAPI, key: str | None
) -> None:
    headers = {"X-Admin-Signup-Key": key} if key is not None else {}
    response = await client.post("/admin/signup", json=signup_body(), headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_SIGNUP_FORBIDDEN"
    assert TEST_ADMIN_SIGNUP_KEY not in response.text
    with cast(Database, app.state.database).connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 2


async def test_admin_signup_disabled_without_server_key(
    client: AsyncClient, settings: Settings
) -> None:
    settings.admin_signup_key = None
    response = await client.post(
        "/admin/signup",
        json=signup_body(),
        headers={"X-Admin-Signup-Key": TEST_ADMIN_SIGNUP_KEY},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ADMIN_SIGNUP_DISABLED"


async def test_signup_key_is_checked_before_database_access(
    client: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = cast(Database, app.state.database)
    monkeypatch.setattr(
        database,
        "get_engine",
        lambda: pytest.fail("가입키 검증 전에 DB에 접근했습니다."),
    )
    response = await client.post("/admin/signup", json=signup_body())
    assert response.status_code == 403


async def test_admin_key_does_not_change_public_signup_role(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/signup",
        json=signup_body(),
        headers={"X-Admin-Signup-Key": TEST_ADMIN_SIGNUP_KEY},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "user"


@pytest.mark.parametrize("field", ["role", "is_active"])
async def test_admin_signup_rejects_extra_privileged_fields(
    client: AsyncClient, field: str
) -> None:
    response = await client.post(
        "/admin/signup",
        json={**signup_body(), field: "admin"},
        headers={"X-Admin-Signup-Key": TEST_ADMIN_SIGNUP_KEY},
    )
    assert response.status_code == 422
    assert TEST_PASSWORD not in response.text
    assert TEST_ADMIN_SIGNUP_KEY not in response.text


@pytest.mark.parametrize(
    "overrides", [{"login_id": "administrator"}, {"email": "admin@example.com"}]
)
async def test_admin_signup_cannot_replace_existing_account(
    client: AsyncClient, app: FastAPI, overrides: dict[str, str]
) -> None:
    response = await client.post(
        "/admin/signup",
        json={**signup_body(), **overrides},
        headers={"X-Admin-Signup-Key": TEST_ADMIN_SIGNUP_KEY},
    )
    assert response.status_code == 409
    with cast(Database, app.state.database).connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 2
        assert (
            connection.execute(text("SELECT COUNT(*) FROM admin_accounts")).scalar_one()
            == 1
        )
        assert (
            connection.execute(
                text("SELECT role FROM users WHERE login_id = :login_id"),
                {"login_id": "existing"},
            ).scalar_one()
            == "user"
        )
