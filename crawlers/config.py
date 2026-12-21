from app.core.config import Settings

from crawlers import BACKEND_DIR


def load_settings() -> Settings:
    return Settings(_env_file=BACKEND_DIR / ".env")  # type: ignore[call-arg]
