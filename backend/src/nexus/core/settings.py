from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    nexus_env: str = "dev"
    database_url_meta: str = "sqlite+aiosqlite:///./nexus_meta.db"
    database_url_demo_async: str = "sqlite+aiosqlite:///./nexus_demo.db"
    database_url_demo: str = "sqlite:///./nexus_demo.db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60


settings = Settings()
