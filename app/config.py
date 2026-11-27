"""Settings from environment (FM_ prefix). No real secrets live in the repo."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FM_", env_file=".env", extra="ignore")

    database_url: str = f"sqlite:///{ROOT}/data/fairmarket.db"
    secret_key: str = "dev-only-change-me-please-0123456789abcdef"  # noqa: S105 - dev default; refused outside dev/test
    env: str = "dev"  # dev | test | staging
    cookie_secure: bool = False
    stale_days: int = 60
    as_of: str = ""  # ISO date override for reproducible demos/tests; empty = today
    evidence_dir: str = f"{ROOT}/data/evidence"
    max_upload_bytes: int = 3 * 1024 * 1024
    max_image_pixels: int = 25_000_000
    session_hours: int = 12
    api_include_synthetic: bool = True
    seed_demo: bool = False
    rate_login_per_min: int = 10
    rate_register_per_hour: int = 10
    rate_report_per_day: int = 10
    rate_anon_page_per_min: int = 600
    login_lock_after: int = 5
    login_lock_minutes: int = 15


settings = Settings()
