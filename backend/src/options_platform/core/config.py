from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OPTIONS_",
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Options Platform API"
    environment: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    cors_origins: list[str] = []
    quote_stale_after_seconds: int = Field(default=900, gt=0)
    alpaca_api_key: SecretStr | None = Field(
        default=None, validation_alias="ALPACA_API_KEY", repr=False
    )
    alpaca_secret_key: SecretStr | None = Field(
        default=None, validation_alias="ALPACA_SECRET_KEY", repr=False
    )

    database_path: str = str(BACKEND_ROOT / "data" / "options.sqlite3")
    openai_api_key: SecretStr | None = Field(default=None, validation_alias="OPENAI_API_KEY", repr=False)
    openai_model: str = "gpt-4.1-mini"
