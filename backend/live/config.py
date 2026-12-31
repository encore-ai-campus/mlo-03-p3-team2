from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

DeploymentColor = Literal["blue", "green", "local"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent / ".env",
        extra="ignore",
        env_ignore_empty=True,
    )

    port: int = Field(default=8000, ge=1, le=65535)
    deployment_color: DeploymentColor = "local"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    database_url: SecretStr | None = None
    db_host: str | None = None
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str = "enshora_live"
    db_user: str | None = None
    db_password: SecretStr | None = None

    kafka_bootstrap_servers: str = "192.168.0.180:9092"
    kafka_product_topic: str = "enshora.catalog.product.v2"
    kafka_product_group_id: str = "enshora-live-product-catalog-v2"
    user_api_base_url: str = "http://127.0.0.1:8000/api"
    admin_api_base_url: str = "http://127.0.0.1:8100/api/admin"
    media_api_base_url: str = "http://127.0.0.1:9997/v3"

    # 운영 쓰기 인계 전에는 API에서 조회만 허용한다.
    db_read_only: bool = True
    crawler_api_enabled: bool = False
    auth_secret_key: SecretStr | None = Field(default=None, min_length=32)
    auth_token_issuer: str = "enshora-api"
    auth_token_audience: str = "enshora-web"

    def get_database_url(self) -> URL:
        if self.database_url is not None:
            return make_url(self.database_url.get_secret_value())

        if (
            not self.db_host
            or not self.db_name
            or not self.db_user
            or not self.db_password
        ):
            raise ValueError("DB 접속 정보가 설정되지 않았습니다.")
        return URL.create(
            "mysql+pymysql",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )
