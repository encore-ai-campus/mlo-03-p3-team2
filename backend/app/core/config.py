from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DeploymentColor = Literal["blue", "green", "local"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    deployment_color: DeploymentColor = "local"
