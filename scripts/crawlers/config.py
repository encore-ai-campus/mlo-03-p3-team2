from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url


class CrawlerError(Exception):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent / ".env",
        env_ignore_empty=True,
        extra="ignore",
    )

    db_url: SecretStr | None = None
    db_host: str | None = None
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str | None = None
    db_user: str | None = None
    db_password: SecretStr | None = None

    def get_database_url(self) -> URL:
        if self.db_url:
            url = make_url(self.db_url.get_secret_value())
            if url.drivername in ("mysql", "mariadb"):
                return url.set(drivername=f"{url.drivername}+pymysql")
            return url

        if (
            not self.db_host
            or not self.db_name
            or not self.db_user
            or not self.db_password
        ):
            raise CrawlerError("DB 접속 정보가 설정되지 않았습니다.")
        return URL.create(
            "mysql+pymysql",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )


def load_settings() -> Settings:
    return Settings()
