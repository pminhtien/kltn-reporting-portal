from functools import lru_cache
from pathlib import Path
from datetime import date

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Đường dẫn không phụ thuộc vào thư mục làm việc của terminal.
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "kltn_sim"
    db_user: str = ""
    db_password: SecretStr = SecretStr("")
    etl_db_host: str = "127.0.0.1"
    etl_db_port: int = Field(default=5432, ge=1, le=65535)
    etl_db_name: str = "kltn_sim"
    etl_db_user: str = ""
    etl_db_password: SecretStr = SecretStr("")
    etl_default_from_month: date = date(2025, 1, 1)
    etl_default_to_month: date = date(2026, 10, 1)
    etl_run_timeout_minutes: int = Field(default=120, ge=1, le=1440)
    cors_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
