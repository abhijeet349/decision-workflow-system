"""Application configuration using pydantic-settings.

Loads configuration from environment variables and .env files.
Provides a centralized, typed configuration for all components.
"""

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "Decision Workflow System"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Paths
    config_dir: str = "./config"
    data_dir: str = "./data"

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "console"

    # External Service Simulation
    external_service_failure_rate: float = 0.1
    external_service_latency_ms: int = 100

    # Retry Configuration Defaults
    default_max_retries: int = 3
    default_retry_backoff_seconds: float = 1.0
    default_retry_backoff_multiplier: float = 2.0

    # State Persistence
    persist_state: bool = True
    state_file: str = "workflow_state.json"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }

    @property
    def config_path(self) -> Path:
        return Path(self.config_dir)

    @property
    def data_path(self) -> Path:
        path = Path(self.data_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def state_file_path(self) -> Path:
        return self.data_path / self.state_file


# Global settings singleton
settings = Settings()
