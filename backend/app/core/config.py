"""Application configuration.

All settings are read from environment variables (or a local ``.env`` file) so that
no secrets are ever committed to source control. See ``backend/.env.example``.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # .../backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- Application -------------------------------------------------------
    app_name: str = "CBA – Commonwealth Bank Australia (demo)"
    environment: str = Field(default="development", description="development | test | production")
    api_prefix: str = "/api"
    log_level: str = "INFO"
    log_json: bool = False
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_base_url: str = "http://localhost:5173"

    # --- Database ----------------------------------------------------------
    mongodb_uri: str = "mongodb://localhost:27017/?directConnection=true"
    mongodb_db: str = "sentinelbank"

    # --- Security ----------------------------------------------------------
    jwt_secret: str = Field(default="", description="Required. Long random string.")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    # Sessions with no API activity for this long are signed out (staff and customers).
    session_idle_minutes: int = 30
    password_reset_minutes: int = 30
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    auth_rate_limit_per_minute: int = 20

    # --- Banking limits -------------------------------------------------------
    currency: str = "INR"
    daily_withdrawal_limit: float = 500_000
    daily_transfer_limit: float = 2_000_000

    # --- Email (optional, for password reset delivery) ----------------------
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@cba-demo.local"
    expose_reset_token_in_dev: bool = True

    # --- Generative AI (Ollama) ----------------------------------------------
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 120.0
    ollama_temperature: float = 0.2

    # --- Machine learning -----------------------------------------------------
    ml_artifacts_dir: Path = BASE_DIR / "app" / "ml_models" / "artifacts"

    # --- Data engineering (Pandas / PySpark) ------------------------------------
    # Datasets the PySpark job may read (data/raw). In Docker this is a read-only mount.
    data_dir: Path = BASE_DIR.parent / "data"
    # Where PySpark writes Parquet/CSV outputs. Must be writable (a volume in Docker).
    spark_output_dir: Path | None = None
    spark_driver_memory: str = "2g"
    spark_timeout_seconds: int = 1800

    # --- Streaming (MongoDB change streams -> windows, detectors, Server-Sent Events) ----
    stream_processor_enabled: bool = True

    # --- Storage / AWS --------------------------------------------------------
    local_storage_dir: Path = BASE_DIR / "storage"
    aws_region: str = "ap-south-1"
    s3_bucket: str = ""
    s3_prefix: str = "sentinelbank"
    cloudwatch_log_group: str = ""
    cloudwatch_enabled: bool = False

    @field_validator("environment")
    @classmethod
    def _env(cls, v: str) -> str:
        v = v.lower()
        if v not in {"development", "test", "production"}:
            raise ValueError("ENVIRONMENT must be development, test or production")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def s3_enabled(self) -> bool:
        return bool(self.s3_bucket)

    def validate_runtime(self) -> None:
        """Fail fast on insecure configuration."""
        if not self.jwt_secret or len(self.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be set to a random string of at least 32 characters.")
        if self.is_production and self.expose_reset_token_in_dev:
            # never leak reset tokens in production regardless of the flag
            object.__setattr__(self, "expose_reset_token_in_dev", False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
