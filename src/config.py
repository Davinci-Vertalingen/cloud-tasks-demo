"""Centralized configuration management using Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8",
    )

    google_cloud_project: str = Field(
        default="davincivertalingen-96854",
        description="Google Cloud project ID",
    )
    google_cloud_tasks_location: str = Field(
        default="europe-west1",
        description="Google Cloud location for Cloud Tasks",
    )
    queue_name: str = Field(
        default="demo-queue",
        description="Cloud Tasks queue name",
    )
    service_url: str = Field(
        default="http://localhost:8080",
        description="Base URL of this service (for Cloud Tasks callbacks)",
    )
    service_account_email: str = Field(
        default="",
        description="Service account email for OIDC token authentication",
    )
    local_mode: bool = Field(
        default=True,
        description="Use local asyncio processing instead of Cloud Tasks",
    )
    task_processing_seconds: int = Field(
        default=5,
        description="Seconds to simulate task processing",
    )


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
