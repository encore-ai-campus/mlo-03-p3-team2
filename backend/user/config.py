from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

DeploymentColor = Literal["blue", "green", "local"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent / ".env",
        extra="ignore",
        env_ignore_empty=True,
    )

    deployment_color: DeploymentColor = "local"
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    database_url: SecretStr | None = None
    db_host: str | None = None
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str | None = None
    db_user: str | None = None
    db_password: SecretStr | None = None
    user_db_name: str | None = None
    user_db_user: str | None = None
    user_db_password: SecretStr | None = None

    auth_secret_key: SecretStr | None = Field(default=None, min_length=32)
    auth_token_expire_minutes: int = Field(default=120, ge=1, le=1440)
    auth_token_issuer: str = "enshora-api"
    auth_token_audience: str = "enshora-web"
    admin_api_base_url: str = "https://enshora.kro.kr/api/admin"
    crawler_api_enabled: bool = False
    test_payment_enabled: bool = False
    kafka_bootstrap_servers: str = "192.168.0.180:9092"
    kafka_broadcast_group_id: str = "enshora-user-broadcast-catalog-v1"
    search_events_enabled: bool = False
    product_search_backend: Literal["mariadb", "elasticsearch"] = "mariadb"
    elasticsearch_url: AnyHttpUrl | None = None
    elasticsearch_user: str | None = None
    elasticsearch_password: SecretStr | None = None
    elasticsearch_ca_cert: Path | None = None
    elasticsearch_product_index: str = Field(
        default="enshora.catalog.product.v2", pattern=r"^[a-z0-9][a-z0-9._-]*$"
    )

    @model_validator(mode="after")
    def validate_product_search(self) -> "Settings":
        if self.product_search_backend == "elasticsearch":
            if self.elasticsearch_url is None:
                raise ValueError("상품 검색용 Elasticsearch 주소를 지정해 주세요.")
            if (
                self.deployment_color != "local"
                and self.elasticsearch_url.scheme != "https"
            ):
                raise ValueError(
                    "운영 상품 검색은 HTTPS Elasticsearch 주소를 사용해야 합니다."
                )
            if bool(self.elasticsearch_user) != bool(self.elasticsearch_password):
                raise ValueError(
                    "Elasticsearch 사용자명과 비밀번호를 함께 지정해 주세요."
                )
        return self

    def get_database_url(self) -> URL:
        if self.database_url is not None:
            url = make_url(self.database_url.get_secret_value())
            if url.get_backend_name() == "sqlite":
                return url
            if (
                url.get_backend_name() not in ("mysql", "mariadb")
                or (self.user_db_name or url.database) != "enshora_user"
            ):
                raise ValueError("User 전용 DB인 enshora_user를 지정해 주세요.")
            return url.set(
                database=self.user_db_name or url.database,
                username=self.user_db_user or url.username,
                password=(
                    self.user_db_password.get_secret_value()
                    if self.user_db_password is not None
                    else url.password
                ),
            )

        database = self.user_db_name or self.db_name or "enshora_user"
        username = self.user_db_user or self.db_user
        password = self.user_db_password or self.db_password
        if database != "enshora_user":
            raise ValueError("User 전용 DB인 enshora_user를 지정해 주세요.")
        if not self.db_host or not username or not password:
            raise ValueError("DB 접속 정보가 설정되지 않았습니다.")
        return URL.create(
            "mysql+pymysql",
            username=username,
            password=password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=database,
            query={"charset": "utf8mb4"},
        )
