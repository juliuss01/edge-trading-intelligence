"""Application settings, read from environment variables or a `.env` file.

Secrets (database password, future API keys) live only in `.env`, which git ignores.
`.env.example` documents every setting with a safe placeholder.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),  # works from backend/ or the repo root
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://edge:edge_dev_password@localhost:5432/edge"
    # Seconds to wait for the database before reporting it unavailable.
    database_connect_timeout: int = 3
    # Origins allowed to call the API from a browser (the Next.js dev server).
    cors_origins: list[str] = ["http://localhost:3000"]
    # Largest file accepted by the upload endpoint. Bigger files: use the `edge-data` CLI.
    max_upload_mb: int = 100


@lru_cache
def get_settings() -> Settings:
    return Settings()
