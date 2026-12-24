from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import Settings
from app.core.security import hash_password
from app.db.connection import Database
from app.main import create_app

TEST_PASSWORD = "test-password-123!"
TEST_SIGNING_KEY = "test-signing-key-for-auth-tests-only-1234567890"
TEST_ADMIN_SIGNUP_KEY = "test-admin-signup-key-for-tests-only-1234567890"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    monkeypatch.chdir(tmp_path)
    for key in (
        "CORS_ALLOWED_ORIGINS",
        "DATABASE_URL",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "AUTH_SECRET_KEY",
        "ADMIN_SIGNUP_KEY",
        "AUTH_TOKEN_EXPIRE_MINUTES",
        "AUTH_TOKEN_ISSUER",
        "AUTH_TOKEN_AUDIENCE",
    ):
        monkeypatch.delenv(key, raising=False)
    return Settings(
        database_url=SecretStr(f"sqlite:///{(tmp_path / 'auth.db').as_posix()}"),
        auth_secret_key=SecretStr(TEST_SIGNING_KEY),
        admin_signup_key=SecretStr(TEST_ADMIN_SIGNUP_KEY),
    )


@pytest.fixture
def seed_users() -> bool:
    return True


@pytest.fixture
def app(settings: Settings, seed_users: bool) -> Iterator[FastAPI]:
    app = create_app(settings)
    database = cast(Database, app.state.database)
    with database.get_engine().begin() as connection:
        # MySQL/MariaDB용 운영 DDL과 같은 컬럼·고유값·권한 제약을 로컬 SQLite에 구성합니다.
        connection.execute(
            text(
                "CREATE TABLE users ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "login_id VARCHAR(50) COLLATE NOCASE NOT NULL UNIQUE, "
                "password_hash VARCHAR(255) NOT NULL, "
                "email VARCHAR(254) COLLATE NOCASE NOT NULL UNIQUE, "
                "role VARCHAR(10) NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')), "
                "is_active BOOLEAN NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)), "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        if seed_users:
            connection.execute(
                text(
                    "INSERT INTO users (login_id, password_hash, email, role) "
                    "VALUES (:login_id, :password_hash, :email, :role)"
                ),
                [
                    {
                        "login_id": "existing",
                        "password_hash": hash_password(TEST_PASSWORD),
                        "email": "existing@example.com",
                        "role": "user",
                    },
                    {
                        "login_id": "administrator",
                        "password_hash": hash_password(TEST_PASSWORD),
                        "email": "admin@example.com",
                        "role": "admin",
                    },
                ],
            )
        connection.execute(
            text(
                "CREATE TABLE admin_accounts ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "login_id VARCHAR(50) COLLATE NOCASE NOT NULL UNIQUE, "
                "password_hash VARCHAR(255) NOT NULL, "
                "email VARCHAR(254) COLLATE NOCASE NOT NULL UNIQUE, "
                "role VARCHAR(10) NOT NULL DEFAULT 'admin' CHECK (role = 'admin'), "
                "is_active BOOLEAN NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)), "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        if seed_users:
            connection.execute(
                text(
                    "INSERT INTO admin_accounts "
                    "(id, login_id, password_hash, email, role, is_active, "
                    "created_at, updated_at) "
                    "SELECT id, login_id, password_hash, email, role, is_active, "
                    "created_at, updated_at FROM users WHERE role = 'admin'"
                )
            )
    try:
        yield app
    finally:
        database.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client
