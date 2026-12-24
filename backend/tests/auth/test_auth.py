from datetime import UTC, datetime, timedelta
from typing import cast

import jwt
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.config import Settings
from app.core.security import create_access_token, verify_password
from app.db.connection import Database
from app.main import create_app
from user.auth.repository import UserRepository

from .conftest import TEST_PASSWORD, TEST_SIGNING_KEY

pytestmark = pytest.mark.anyio


async def test_signup_normalizes_and_persists_hashed_password(
    client: AsyncClient, app: FastAPI
) -> None:
    response = await client.post(
        "/signup",
        json={
            "login_id": " New.User ",
            "password": TEST_PASSWORD,
            "email": "New@Example.com",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["login_id"] == "new.user"
    assert body["email"] == "new@example.com"
    assert body["role"] == "user"
    assert body["is_active"] is True
    assert body["created_at"] and body["updated_at"]
    assert "password" not in response.text
    assert response.headers["cache-control"] == "no-store"
    database = cast(Database, app.state.database)
    with database.connect() as connection:
        stored_hash = connection.execute(
            text("SELECT password_hash FROM users WHERE id = :id"), {"id": body["id"]}
        ).scalar_one()
    assert stored_hash != TEST_PASSWORD
    assert stored_hash.startswith("$argon2id$")
    assert verify_password(TEST_PASSWORD, stored_hash)
    login = await client.post(
        "/login", json={"login_id": "NEW.USER", "password": TEST_PASSWORD}
    )
    assert login.status_code == 200


@pytest.mark.parametrize(
    "overrides", [{"login_id": "EXISTING"}, {"email": "EXISTING@example.com"}]
)
async def test_duplicate_signup_is_atomic(
    client: AsyncClient, app: FastAPI, overrides: dict[str, str]
) -> None:
    response = await client.post(
        "/signup",
        json={
            "login_id": "new-user",
            "password": TEST_PASSWORD,
            "email": "new@example.com",
            **overrides,
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ACCOUNT_ALREADY_EXISTS"
    with cast(Database, app.state.database).connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 2


@pytest.mark.parametrize(
    "overrides",
    [
        {"role": "admin"},
        {"is_active": False},
        {"id": 1},
        {"login_id": "a"},
        {"login_id": "x' OR 1=1 --"},
        {"login_id": "a" * 51},
        {"password": "short"},
        {"password": "a" * 129},
        {"email": "not-an-email"},
    ],
)
async def test_signup_rejects_invalid_or_privileged_fields(
    client: AsyncClient, overrides: dict[str, object]
) -> None:
    response = await client.post(
        "/signup",
        json={
            "login_id": "new-user",
            "password": TEST_PASSWORD,
            "email": "new@example.com",
            **overrides,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert TEST_PASSWORD not in response.text
    assert "short" not in response.text


@pytest.mark.parametrize(
    ("path", "login_id", "expected_status"),
    [
        ("/login", "existing", 200),
        ("/admin", "administrator", 200),
        ("/admin", "existing", 401),
        ("/login", "administrator", 401),
    ],
)
async def test_user_and_admin_login_are_separate(
    client: AsyncClient,
    settings: Settings,
    path: str,
    login_id: str,
    expected_status: int,
) -> None:
    response = await client.post(
        path, json={"login_id": login_id, "password": TEST_PASSWORD}
    )
    assert response.status_code == expected_status
    if expected_status == 200:
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["expires_in"] == 1800
        assert "password_hash" not in response.text
        claims = jwt.decode(
            body["access_token"],
            TEST_SIGNING_KEY,
            algorithms=["HS256"],
            audience=settings.auth_token_audience,
            issuer=settings.auth_token_issuer,
        )
        assert claims["sub"] == str(body["user"]["id"])
        assert claims["role"] == body["user"]["role"]
        assert claims["exp"] - claims["iat"] == 1800
        assert "email" not in claims
    else:
        assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
        assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    ("login_id", "password"),
    [
        ("missing", TEST_PASSWORD),
        ("existing", "wrong-password"),
        ("existing", "' OR 1=1 --"),
    ],
)
async def test_login_failure_is_generic(
    client: AsyncClient, login_id: str, password: str
) -> None:
    response = await client.post(
        "/login", json={"login_id": login_id, "password": password}
    )
    assert response.status_code == 401
    assert response.json() == {
        "error": {
            "code": "INVALID_CREDENTIALS",
            "message": "아이디 또는 비밀번호를 확인해 주세요.",
        }
    }


async def test_me_and_admin_authorization(client: AsyncClient) -> None:
    login = await client.post(
        "/login", json={"login_id": "existing", "password": TEST_PASSWORD}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    me = await client.get("/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["login_id"] == "existing"
    assert "password" not in me.text
    denied = await client.get("/admin/me", headers=headers)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "ADMIN_REQUIRED"
    admin = await client.post(
        "/admin", json={"login_id": "administrator", "password": TEST_PASSWORD}
    )
    allowed = await client.get(
        "/admin/me", headers={"Authorization": f"Bearer {admin.json()['access_token']}"}
    )
    assert allowed.status_code == 200
    assert allowed.json()["role"] == "admin"


@pytest.mark.parametrize("authorization", [None, "Basic abc", "Bearer not-a-jwt"])
async def test_missing_or_invalid_token(
    client: AsyncClient, authorization: str | None
) -> None:
    headers = {"Authorization": authorization} if authorization else {}
    response = await client.get("/me", headers=headers)
    assert response.status_code == 401
    assert "error" in response.json()


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": 1},
        {"aud": "another-app"},
        {"iss": "another-issuer"},
        {"sub": "0"},
        {"sub": "9223372036854775808"},
        {"role": "owner"},
        {"role": "admin"},
    ],
)
async def test_invalid_signed_claims(
    client: AsyncClient, overrides: dict[str, object]
) -> None:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": "1",
        "role": "user",
        "iat": now,
        "exp": now + timedelta(minutes=30),
        "iss": "enshora-api",
        "aud": "enshora-web",
        **overrides,
    }
    token = jwt.encode(claims, TEST_SIGNING_KEY, algorithm="HS256")
    response = await client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_wrong_signature_rejected(
    client: AsyncClient, settings: Settings
) -> None:
    token = create_access_token(1, "user", settings)
    claims = jwt.decode(token, options={"verify_signature": False})
    forged = jwt.encode(
        claims, "a-different-signing-key-at-least-32-characters", algorithm="HS256"
    )
    response = await client.get("/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


@pytest.mark.parametrize("change", ["disable", "delete", "change-role"])
async def test_account_changes_invalidate_token(
    client: AsyncClient, app: FastAPI, change: str
) -> None:
    login = await client.post(
        "/login", json={"login_id": "existing", "password": TEST_PASSWORD}
    )
    user_id = login.json()["user"]["id"]
    with cast(Database, app.state.database).get_engine().begin() as connection:
        if change == "disable":
            statement = "UPDATE users SET is_active = 0 WHERE id = :id"
        elif change == "delete":
            statement = "DELETE FROM users WHERE id = :id"
        else:
            statement = "UPDATE users SET role = 'admin' WHERE id = :id"
        connection.execute(text(statement), {"id": user_id})
    response = await client.get(
        "/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"}
    )
    assert response.status_code == 401
    if change == "disable":
        retry = await client.post(
            "/login", json={"login_id": "existing", "password": TEST_PASSWORD}
        )
        assert retry.status_code == 401


async def test_repository_binds_values_instead_of_interpolating_sql(
    app: FastAPI,
) -> None:
    login_id = "literal'; DROP TABLE users; --"
    with cast(Database, app.state.database).connect() as connection:
        repository = UserRepository(connection)
        user = repository.create_user(login_id, "test-only-hash", "literal@example.com")
        assert user.login_id == login_id
        assert connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 3


async def test_invalid_stored_password_hash_is_rejected(
    client: AsyncClient, app: FastAPI
) -> None:
    with cast(Database, app.state.database).get_engine().begin() as connection:
        connection.execute(
            text("UPDATE users SET password_hash = :hash WHERE login_id = :login_id"),
            {"hash": "invalid-stored-hash", "login_id": "existing"},
        )
    response = await client.post(
        "/login", json={"login_id": "existing", "password": TEST_PASSWORD}
    )
    assert response.status_code == 401


async def test_missing_signing_key_fails_closed(
    client: AsyncClient, app: FastAPI, settings: Settings
) -> None:
    settings.auth_secret_key = None
    response = await client.post(
        "/login", json={"login_id": "existing", "password": TEST_PASSWORD}
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AUTH_NOT_CONFIGURED"


async def test_database_failure_does_not_leak_connection_information(
    settings: Settings,
) -> None:
    settings.database_url = None
    settings.db_host = None
    app = create_app(settings)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.post(
            "/login", json={"login_id": "existing", "password": TEST_PASSWORD}
        )
        missing_token = await client.get("/me")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"
    assert TEST_PASSWORD not in response.text
    assert missing_token.status_code == 401
