import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from admin.application import create_app
from admin.config import Settings
from admin.db import Database

BACKEND = Path(__file__).resolve().parents[2]
SIGNING_KEY = "admin-test-signing-key-" * 2
SIGNUP_KEY = "admin-test-signup-key-" * 2
ACCOUNT = {
    "login_id": "manager",
    "email": "manager@example.com",
    "password": "test-password",
}


def seed_database(database: Database, *, include_admin: bool = True) -> None:
    schema = (BACKEND / "user/sql/001_schema.sql").read_text(encoding="utf-8")
    if include_admin:
        schema += (BACKEND / "admin/sql/001_admin_accounts.sql").read_text(
            encoding="utf-8"
        )
    seed = (BACKEND / "user/sql/002_demo_seed.sql").read_text(encoding="utf-8")
    with database.connect() as conn:
        conn.connection.driver_connection.executescript(
            "PRAGMA foreign_keys=ON;\n"
            + sqlite_schema(schema)
            + seed.split("START TRANSACTION;")[1].replace("COMMIT;", "")
        )


def sqlite_schema(schema: str) -> str:
    schema = schema.replace(
        "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
    )
    schema = schema.replace(" ON UPDATE CURRENT_TIMESTAMP(6)", "")
    schema = schema.replace("CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP")
    schema = schema.replace("CHAR_LENGTH", "length")
    schema = re.sub(r",\n    KEY ix_[^\n,]+ \([^)]*\)", "", schema)
    schema = re.sub(r"UNIQUE KEY (\w+)", r"CONSTRAINT \1 UNIQUE", schema)
    return re.sub(r" ENGINE=InnoDB[^;]+", "", schema)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(
        Settings(
            _env_file=None,
            admin_database_url=f"sqlite:///{(tmp_path / 'enshora.db').as_posix()}",
            admin_signup_key=SIGNUP_KEY,
            ADMIN_AUTH_SECRET_KEY=SIGNING_KEY,
        )
    )
    seed_database(app.state.database)
    with TestClient(app) as api:
        yield api


def signup(client: TestClient) -> None:
    response = client.post(
        "/api/admin/signup", json=ACCOUNT, headers={"X-Admin-Signup-Key": SIGNUP_KEY}
    )
    assert response.status_code == 201
    assert response.json()["role"] == "admin"
    assert "password_hash" not in response.json()


def login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/admin", json={"login_id": " MANAGER ", "password": ACCOUNT["password"]}
    )
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["user"]["login_id"] == "manager"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_signup_key_and_duplicate(client: TestClient) -> None:
    assert client.post("/api/admin/signup", json=ACCOUNT).status_code == 403
    signup(client)
    duplicate = client.post(
        "/api/admin/signup", json=ACCOUNT, headers={"X-Admin-Signup-Key": SIGNUP_KEY}
    )
    assert duplicate.status_code == 409


def test_login_and_revocation(client: TestClient) -> None:
    signup(client)
    assert (
        client.post(
            "/api/admin", json={"login_id": "manager", "password": "wrong-password"}
        ).status_code
        == 401
    )
    headers = login(client)
    assert client.get("/api/admin/me", headers=headers).json()["role"] == "admin"
    with client.app.state.database.connect() as conn:
        conn.execute(text("UPDATE admin_accounts SET is_active = 0"))
        conn.commit()
    assert client.get("/api/admin/me", headers=headers).status_code == 401


@pytest.mark.parametrize("profile", ["user", "expired"])
def test_rejects_other_or_expired_tokens(client: TestClient, profile: str) -> None:
    signup(client)
    now = datetime.now(UTC)
    claims = {
        "sub": "1",
        "role": "user" if profile == "user" else "admin",
        "iss": "enshora-api" if profile == "user" else "enshora-admin-api",
        "aud": "enshora-web" if profile == "user" else "enshora-admin-web",
        "iat": now - timedelta(minutes=2),
        "exp": now + timedelta(minutes=1 if profile == "user" else -1),
    }
    token = jwt.encode(claims, SIGNING_KEY, algorithm="HS256")
    response = client.get("/api/admin/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_reads_require_admin_and_preserve_pagination(client: TestClient) -> None:
    paths = ("/dashboard", "/products", "/broadcasts", "/orders")
    for path in paths:
        assert client.get(f"/api/admin{path}").status_code == 401

    signup(client)
    headers = login(client)
    for path in paths:
        result = client.get(f"/api/admin{path}", headers=headers)
        assert result.status_code == 200
        assert result.headers["Cache-Control"] == "no-store"

    result = client.get("/api/admin/products?limit=1", headers=headers).json()
    first_id = result["items"][0]["id"]
    assert result["next_after_id"] == first_id
    result = client.get(
        f"/api/admin/products?after_id={first_id}", headers=headers
    ).json()
    assert all(item["id"] > first_id for item in result["items"])
    assert client.get("/api/admin/products?limit=0", headers=headers).status_code == 422
    with client.app.state.database.connect() as conn:
        expected_orders = conn.execute(
            text(
                "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) FROM orders WHERE status = 'paid'"
            )
        ).one()
    dashboard = client.get("/api/admin/dashboard", headers=headers).json()
    assert dashboard["paid_order_count"] == expected_orders[0]
    assert dashboard["paid_order_amount"] == expected_orders[1]


def test_health_and_missing_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADMIN_DATABASE_URL", raising=False)
    with TestClient(
        create_app(Settings(_env_file=None, ADMIN_AUTH_SECRET_KEY=SIGNING_KEY))
    ) as api:
        assert api.get("/health").json() == {"status": "ok", "service": "admin"}
        response = api.post(
            "/api/admin", json={"login_id": "manager", "password": "test"}
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"


@pytest.mark.parametrize("color", ["blue", "green"])
def test_deployment_health_color(color: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_COLOR", color)
    with TestClient(create_app(Settings(_env_file=None))) as api:
        response = api.get("/api/admin/health")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json() == {
            "status": "ok",
            "service": "admin",
            "deployment_color": color,
        }


def test_separate_admin_and_source_databases(tmp_path: Path) -> None:
    admin_url = f"sqlite:///{(tmp_path / 'admin.db').as_posix()}"
    source_url = f"sqlite:///{(tmp_path / 'source.db').as_posix()}"
    app = create_app(
        Settings(
            _env_file=None,
            admin_database_url=admin_url,
            admin_source_database_url=source_url,
            admin_signup_key=SIGNUP_KEY,
            ADMIN_AUTH_SECRET_KEY=SIGNING_KEY,
        )
    )
    ddl = (BACKEND / "admin/sql/001_admin_accounts.sql").read_text(encoding="utf-8")
    with app.state.database.connect() as conn:
        conn.execute(text(sqlite_schema(ddl)))
    seed_database(app.state.source_database, include_admin=False)
    with TestClient(app) as api:
        signup(api)
        headers = login(api)
        assert api.get("/api/admin/me", headers=headers).status_code == 200
        for path in ("dashboard", "products", "broadcasts", "orders"):
            assert api.get(f"/api/admin/{path}", headers=headers).status_code == 200
