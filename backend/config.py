
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "Personal Finance and Purchase Optimization"
    app_version: str = "0.1.0"

    database_url: str

    database_pool_size: int = 40
    database_max_overflow: int = 0
    database_pool_timeout: int = 5

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
