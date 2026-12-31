from pathlib import Path
from typing import ClassVar, Literal

from pydantic import Field, HttpUrl, SecretStr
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
    admin_database_url: SecretStr | None = None
    admin_hdfs_url: HttpUrl | None = None
    admin_yarn_url: HttpUrl | None = None
    admin_kafka_connect_url: HttpUrl | None = None
    admin_prometheus_url: HttpUrl | None = None
    admin_minio_urls: list[HttpUrl] = Field(default_factory=list)
    admin_minio_metrics_token: SecretStr | None = None
    admin_spark_history_url: HttpUrl | None = None
    admin_signup_key: SecretStr | None = Field(default=None, min_length=32)
    auth_secret_key: SecretStr | None = Field(
        default=None, min_length=32, validation_alias="ADMIN_AUTH_SECRET_KEY"
    )
    auth_token_expire_minutes: int = Field(
        default=480, ge=1, le=1440, validation_alias="ADMIN_AUTH_TOKEN_EXPIRE_MINUTES"
    )
    auth_token_issuer: ClassVar[str] = "enshora-admin-api"
    auth_token_audience: ClassVar[str] = "enshora-admin-web"
    kafka_bootstrap_servers: str = Field(
        default="192.168.0.180:9092", validation_alias="ADMIN_KAFKA_BOOTSTRAP_SERVERS"
    )
    kafka_group_id: str = Field(
        default="enshora-admin-realtime-v1", validation_alias="ADMIN_KAFKA_GROUP_ID"
    )
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://127.0.0.1:5173", "http://localhost:5173"],
        validation_alias="ADMIN_CORS_ALLOWED_ORIGINS",
    )

    def get_database_url(self) -> URL:
        if self.admin_database_url is None:
            raise ValueError("관리자 DB 접속 정보가 설정되지 않았습니다.")
        url = make_url(self.admin_database_url.get_secret_value())
        if url.get_backend_name() == "sqlite":
            return url
        if (
            url.get_backend_name() not in ("mysql", "mariadb")
            or url.database != "enshora_admin"
        ):
            raise ValueError("관리자 전용 DB인 enshora_admin을 지정해 주세요.")
        return url
