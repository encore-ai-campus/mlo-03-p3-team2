from pathlib import Path

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError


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
    user_api_base_url: HttpUrl | None = None
    minio_endpoint: HttpUrl | None = None
    minio_access_key: str | None = None
    minio_secret_key: SecretStr | None = None
    crawler_journal_path: Path = Path.home() / ".enshora-crawler" / "pending.sqlite3"
    crawler_test_db_url: SecretStr | None = None
    crawler_initial_db_url: SecretStr | None = None

    def for_initial_load(self) -> "Settings":
        if self.crawler_initial_db_url is None:
            raise CrawlerError("초기 적재에는 CRAWLER_INITIAL_DB_URL이 필요합니다.")
        try:
            url = make_url(self.crawler_initial_db_url.get_secret_value())
        except ArgumentError as exc:
            raise CrawlerError("CRAWLER_INITIAL_DB_URL 형식을 확인해 주세요.") from exc
        if url.database != "enshora_user" or url.get_backend_name() not in (
            "mysql",
            "mariadb",
        ):
            raise CrawlerError("초기 적재에는 MariaDB의 enshora_user를 지정해 주세요.")
        return self.model_copy(update={"db_url": self.crawler_initial_db_url})

    def for_test_copies(self) -> "Settings":
        if self.crawler_test_db_url is None:
            raise CrawlerError("--copies에는 격리된 CRAWLER_TEST_DB_URL이 필요합니다.")
        try:
            url = make_url(self.crawler_test_db_url.get_secret_value())
        except ArgumentError as exc:
            raise CrawlerError("CRAWLER_TEST_DB_URL 형식을 확인해 주세요.") from exc
        if url.get_backend_name() != "sqlite" and not (url.database or "").endswith(
            "_test"
        ):
            raise CrawlerError("--copies는 SQLite 또는 _test DB에서 실행해 주세요.")
        return self.model_copy(update={"db_url": self.crawler_test_db_url})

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
