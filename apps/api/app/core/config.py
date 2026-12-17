"""Runtime settings loaded from the environment."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process settings. Secrets stay in the environment, not in code."""

    model_config = SettingsConfigDict(
        env_prefix="RETAILOPS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "local"
    log_level: str = "INFO"
    database_url: str | None = None
    app_database_url: str | None = None
    pipeline_db: str = "data/pipelines/runs.sqlite"
    prefect_api_url: str | None = None
    # "record" stores pipeline requests only. "local" starts `pipelines.cli` as a
    # child process of the API for the flows the API allows.
    pipeline_runner: str = "record"
    training_config: str = "configs/models/phase03.yaml"
    data_root: str = "data"
    mlflow_tracking_uri: str | None = None
    registered_model: str = "retailops-demand"
    session_hours: int = 8
    login_limit: int = 5
    login_window_seconds: int = 60
    admin_username: str | None = None
    admin_password: str | None = None
    monitoring_db: str = ""
    monitoring_policy: str = "configs/monitoring/policy.yaml"
    demo_mode: bool = False
    forecast_worker: str = "auto"
    forecast_warmup: bool = False

    def resolved_database_url(self) -> str:
        """SQLAlchemy URL. An explicit app URL wins. A PostgreSQL URL gains the psycopg driver."""
        if self.app_database_url:
            return self.app_database_url
        raw = (self.database_url or "").strip()
        if raw.startswith("postgresql://"):
            return "postgresql+psycopg://" + raw.removeprefix("postgresql://")
        if raw.startswith("postgresql+psycopg://"):
            return raw
        return ""


def get_settings() -> Settings:
    """Load settings once per process from the environment."""
    return Settings()
