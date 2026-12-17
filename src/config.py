"""Application configuration management."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import yaml
from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
CONFIG_YAML_PATH = BASE_DIR / "config.yaml"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DB_PATH = DATA_DIR / "weather_agent.db"
SCHEDULER_DB_PATH = DATA_DIR / "scheduler_jobs.db"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=False)


@dataclass
class AppConfig:
    """Runtime configuration for the Weather Email Agent."""

    groq_api_key: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    groq_model: str = field(
        default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    )
    gnews_api_key: str = field(default_factory=lambda: os.getenv("GNEWS_API_KEY", ""))
    gmail_app_password: str = field(
        default_factory=lambda: os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "")
    )
    default_sender_gmail: str = field(
        default_factory=lambda: os.getenv("DEFAULT_SENDER_GMAIL", "")
    )
    default_receiver_email: str = field(
        default_factory=lambda: os.getenv("DEFAULT_RECEIVER_EMAIL", "")
    )
    app_timezone: str = field(default_factory=lambda: os.getenv("APP_TIMEZONE", "UTC"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    db_path: Path = DB_PATH
    scheduler_db_path: Path = SCHEDULER_DB_PATH

    # API Endpoints
    open_meteo_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_air_quality_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality"

    # Network & Retry
    request_timeout: int = 15
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_fallback_port: int = 465
    smtp_fallback_enabled: bool = True
    smtp_timeout: int = 20

    def reload(self) -> None:
        """Reload environment variables from .env."""
        if ENV_PATH.exists():
            load_dotenv(dotenv_path=ENV_PATH, override=True)
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.gnews_api_key = os.getenv("GNEWS_API_KEY", "")
        self.gmail_app_password = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "")
        self.default_sender_gmail = os.getenv("DEFAULT_SENDER_GMAIL", "")
        self.default_receiver_email = os.getenv("DEFAULT_RECEIVER_EMAIL", "")
        self.app_timezone = os.getenv("APP_TIMEZONE", "UTC")
        self.log_level = os.getenv("LOG_LEVEL", "INFO")

    @staticmethod
    def update_env_var(key: str, value: str) -> None:
        """Persist a non-password or Groq key setting to .env."""
        if not ENV_PATH.exists():
            ENV_PATH.touch()
        set_key(str(ENV_PATH), key, value)
        os.environ[key] = value


def load_yaml_config(path: Path = CONFIG_YAML_PATH) -> dict[str, Any]:
    """Load and parse config.yaml safely."""
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError("config.yaml must contain a top-level YAML mapping.")
    return data


def validate_runtime_config(yaml_cfg: dict[str, Any], app_cfg: AppConfig) -> list[str]:
    """Validate required environment variables and config.yaml fields."""
    errors: list[str] = []

    if not app_cfg.gnews_api_key:
        errors.append("Missing environment variable: GNEWS_API_KEY")
    if not app_cfg.groq_api_key:
        errors.append("Missing environment variable: GROQ_API_KEY")
    if not app_cfg.groq_model:
        errors.append("Missing environment variable: GROQ_MODEL")
    if not app_cfg.gmail_app_password:
        errors.append("Missing environment variable: GMAIL_APP_PASSWORD")

    weather = yaml_cfg.get("weather") or {}
    if not weather.get("city"):
        errors.append("Missing config.yaml field: weather.city")
    if not weather.get("country"):
        errors.append("Missing config.yaml field: weather.country")

    news = yaml_cfg.get("news") or {}
    indian = news.get("indian") or {}
    intl = news.get("international") or {}
    if not indian.get("country") or not indian.get("max_articles"):
        errors.append("Missing config.yaml fields: news.indian.country / max_articles")
    if not intl.get("category") or not intl.get("max_articles"):
        errors.append("Missing config.yaml fields: news.international.category / max_articles")

    email = yaml_cfg.get("email") or {}
    if not email.get("sender"):
        errors.append("Missing config.yaml field: email.sender")
    receivers = email.get("receivers") or []
    if not isinstance(receivers, list) or not any(str(r).strip() for r in receivers):
        errors.append("Missing config.yaml field: email.receivers")
    if not email.get("smtp_host"):
        errors.append("Missing config.yaml field: email.smtp_host")
    if not email.get("smtp_port"):
        errors.append("Missing config.yaml field: email.smtp_port")

    return errors
