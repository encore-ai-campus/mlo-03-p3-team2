from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings


def test_database_environment_and_secret_redaction(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_PORT", "3307")
    monkeypatch.setenv("DB_NAME", "test_database")
    monkeypatch.setenv("DB_USER", "test_user")
    monkeypatch.setenv("DB_PASSWORD", "test@password:/%")
    monkeypatch.setenv("ADMIN_DB_NAME", "enshora_admin")
    monkeypatch.setenv("ADMIN_DB_USER", "enshora_admin_app")
    monkeypatch.setenv("ADMIN_DB_PASSWORD", "admin@password:/%")
    monkeypatch.setenv(
        "AUTH_SECRET_KEY", "test-auth-secret-at-least-32-characters-long"
    )
    monkeypatch.setenv(
        "ADMIN_SIGNUP_KEY", "test-admin-signup-secret-at-least-32-characters"
    )
    settings = Settings()
    url = settings.get_database_url()
    assert url.drivername == "mysql+pymysql"
    assert url.host == "localhost"
    assert url.port == 3307
    assert url.database == "test_database"
    assert url.password == "test@password:/%"
    admin_url = settings.get_database_url(settings.admin_db_name, service="admin")
    assert admin_url.database == "enshora_admin"
    assert admin_url.username == "enshora_admin_app"
    assert admin_url.password == "admin@password:/%"
    assert "test@password:/%" not in repr(settings)
    assert "test@password:/%" not in str(url)
    assert "admin@password:/%" not in repr(settings)
    assert "test-auth-secret-at-least-32-characters-long" not in repr(settings)
    assert "test-admin-signup-secret-at-least-32-characters" not in repr(settings)


@pytest.mark.parametrize("key_name", ["auth_secret_key", "admin_signup_key"])
def test_short_authentication_key_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, key_name: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValidationError):
        Settings(**{key_name: SecretStr("short")})
