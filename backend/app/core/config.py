from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

DeploymentColor = Literal["blue", "green", "local"]
ProductDbLayout = Literal["legacy", "split"]
DatabaseService = Literal["admin", "live", "video", "user"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", env_ignore_empty=True
    )

    deployment_color: DeploymentColor = "local"
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    database_url: SecretStr | None = None
    product_db_layout: ProductDbLayout = "legacy"
    live_product_image_dir: Path | None = None
    temp_shorts_manifest_path: Path | None = None
    temp_shorts_media_base_url: str = Field(
        default="/media/shorts/pixabay", pattern=r"^/([^/\\\s?#][^\\\s?#]*)?$"
    )
    db_host: str | None = None
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str | None = None
    db_user: str | None = None
    db_password: SecretStr | None = None
    admin_db_name: str | None = None
    live_db_name: str | None = None
    video_db_name: str | None = None
    user_db_name: str | None = None
    admin_db_user: str | None = None
    live_db_user: str | None = None
    video_db_user: str | None = None
    user_db_user: str | None = None
    admin_db_password: SecretStr | None = None
    live_db_password: SecretStr | None = None
    video_db_password: SecretStr | None = None
    user_db_password: SecretStr | None = None

    elasticsearch_url: str | None = None
    elasticsearch_user: str | None = None
    elasticsearch_password: SecretStr | None = None
    elasticsearch_ca_cert: Path | None = None
    elasticsearch_product_index: str = Field(default="enshora_products", min_length=1)
    elasticsearch_product_name_field: str = Field(default="product_name", min_length=1)

    kafka_bootstrap_servers: str | None = None
    kafka_product_topic: str = Field(default="product-events", min_length=1)
    kafka_broadcast_topic: str = Field(default="broadcast-events", min_length=1)
    kafka_broadcast_consumer_enabled: bool = False

    auth_secret_key: SecretStr | None = Field(default=None, min_length=32)
    admin_signup_key: SecretStr | None = Field(default=None, min_length=32)
    auth_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    auth_token_issuer: str = "enshora-api"
    auth_token_audience: str = "enshora-web"
    live_publisher_key: SecretStr | None = Field(default=None, min_length=32)

    def get_database_url(
        self,
        database_name: str | None = None,
        service: DatabaseService | None = None,
    ) -> URL:
        service_user = getattr(self, f"{service}_db_user") if service else None
        service_password = getattr(self, f"{service}_db_password") if service else None
        if self.database_url is not None:
            url = make_url(self.database_url.get_secret_value())
            if (
                url.get_backend_name() in ("mysql", "mariadb")
                and (database_name or service_user or service_password is not None)
            ):
                return url.set(
                    database=database_name or url.database,
                    username=service_user or url.username,
                    password=(
                        service_password.get_secret_value()
                        if service_password is not None
                        else url.password
                    ),
                )
            return url
        database = database_name or self.db_name
        username = service_user or self.db_user
        password = service_password or self.db_password
        if not all((self.db_host, database, username, password)):
            raise ValueError("DB 접속 정보가 설정되지 않았습니다.")
        return URL.create(
            "mysql+pymysql",
            username=username,
            password=(password.get_secret_value() if password is not None else None),
            host=self.db_host,
            port=self.db_port,
            database=database,
            query={"charset": "utf8mb4"},
        )
