"""Runtime settings. Mock vs live is configuration only — never branch on it in domain logic."""

from enum import StrEnum
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AdapterMode(StrEnum):
    mock = "mock"
    live = "live"


class DataOrigin(StrEnum):
    mock = "mock"
    live = "live"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RAILSIGHT_", env_file=("../../.env", ".env"), extra="ignore"
    )

    env: str = "local"
    data_origin: DataOrigin = DataOrigin.mock

    # One switch per port (docs/project01.md §1.1)
    inference: AdapterMode = AdapterMode.mock
    description: AdapterMode = AdapterMode.mock
    consist: AdapterMode = AdapterMode.mock
    train_running: AdapterMode = AdapterMode.mock
    notifier: AdapterMode = AdapterMode.mock
    maintenance_sink: AdapterMode = AdapterMode.mock

    database_url: str = "postgresql+asyncpg://railsight:railsight@localhost:5432/railsight"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint_url: str = "http://localhost:8333"
    s3_access_key: str = "railsight"
    s3_secret_key: str = "railsight-dev-secret"
    s3_bucket_raw: str = "railsight-raw"
    cors_origins: str = "http://localhost:5173"  # comma-separated

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def adapter_modes(self) -> dict[str, AdapterMode]:
        return {
            "inference": self.inference,
            "description": self.description,
            "consist": self.consist,
            "train_running": self.train_running,
            "notifier": self.notifier,
            "maintenance_sink": self.maintenance_sink,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
