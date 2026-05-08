from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Powered Alert Management"
    environment: str = "local"
    database_url: str = "sqlite:///./ai_alerts.db"
    model_dir: str = "models"

    # Security
    jwt_secret_key: str = "change-this-secret-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    demo_admin_username: str = "admin"
    demo_admin_password: str = "admin123"
    api_key: str = "demo-api-key"
    allow_header_auth_fallback: bool = True

    # Alerting / MLOps operations
    alert_suppression_minutes: int = 30
    drift_psi_threshold: float = 0.20
    retrain_false_positive_threshold: float = 0.30
    challenger_default_traffic_percent: int = 10
    notification_dry_run: bool = True
    slack_webhook_url: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    default_notification_email: str = "ops@example.com"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
