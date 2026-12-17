"""Application entry point for the Weather & News Email Agent."""

from __future__ import annotations

import sys
from typing import Any

from src.config import AppConfig, load_yaml_config, validate_runtime_config
from src.services.ai_service import AIService
from src.services.email_service import EmailService
from src.services.location_service import LocationService
from src.services.news_service import NewsService
from src.services.weather_service import WeatherService
from src.utils.logger import get_logger
from src.utils.security import redact_secrets

logger = get_logger(__name__)


def run_agent() -> int:
    """Execute the one-shot Weather & News Email Agent workflow."""
    app_cfg = AppConfig()
    secrets = [
        app_cfg.gnews_api_key,
        app_cfg.groq_api_key,
        app_cfg.gmail_app_password,
    ]

    try:
        yaml_cfg = load_yaml_config()
    except Exception as exc:
        msg = f"Configuration error: {redact_secrets(str(exc), secrets)}"
        logger.error(msg)
        print(msg)
        return 1

    errors = validate_runtime_config(yaml_cfg, app_cfg)
    if errors:
        for err in errors:
            logger.error(err)
            print(f"Configuration error: {err}")
        return 1

    weather_cfg: dict[str, Any] = yaml_cfg["weather"]
    news_cfg: dict[str, Any] = yaml_cfg["news"]
    email_cfg: dict[str, Any] = yaml_cfg["email"]
    exec_cfg: dict[str, Any] = yaml_cfg.get("execution") or {}

    app_cfg.smtp_host = str(email_cfg.get("smtp_host", app_cfg.smtp_host))
    app_cfg.smtp_port = int(email_cfg.get("smtp_port", app_cfg.smtp_port))
    app_cfg.smtp_fallback_port = int(
        email_cfg.get("smtp_fallback_port", app_cfg.smtp_fallback_port)
    )
    app_cfg.smtp_fallback_enabled = bool(
        email_cfg.get("smtp_fallback_enabled", app_cfg.smtp_fallback_enabled)
    )
    app_cfg.smtp_timeout = int(email_cfg.get("smtp_timeout", app_cfg.smtp_timeout))

    city = str(weather_cfg["city"]).strip()
    country = str(weather_cfg["country"]).strip()
    query = f"{city}, {country}"

    try:
        loc_service = LocationService(app_cfg)
        locations = loc_service.search_by_name(city, count=5)
        if not locations:
            raise RuntimeError(f"Could not resolve location: {query}")
        matched = next(
            (loc for loc in locations if country.lower() in (loc.country or "").lower()),
            locations[0],
        )

        weather_service = WeatherService(app_cfg)
        weather_data = weather_service.fetch_weather(
            matched.latitude, matched.longitude, matched.timezone
        )
        current_weather = weather_data.get("current") or {}
    except Exception as exc:
        msg = f"Weather retrieval failed: {redact_secrets(str(exc), secrets)}"
        logger.error(msg)
        print(msg)
        return 1

    try:
        news_service = NewsService(app_cfg)
        indian_cfg = news_cfg["indian"]
        intl_cfg = news_cfg["international"]
        news_result = news_service.fetch_indian_and_international(
            indian_country=str(indian_cfg["country"]),
            indian_max=int(indian_cfg["max_articles"]),
            international_category=str(intl_cfg["category"]),
            international_max=int(intl_cfg["max_articles"]),
            lang=str(news_cfg.get("language", "en")),
        )
        indian_articles = [a.__dict__ for a in news_result["indian"]]
        intl_articles = [a.__dict__ for a in news_result["international"]]
    except Exception as exc:
        msg = f"News retrieval failed: {redact_secrets(str(exc), secrets)}"
        logger.error(msg)
        print(msg)
        return 1

    try:
        ai_service = AIService(app_cfg)
        email_content = ai_service.generate_weather_news_email(
            location_label=matched.display_name,
            current_weather=current_weather,
            indian_news=indian_articles,
            international_news=intl_articles,
        )
    except Exception as exc:
        msg = f"Groq AI processing failed: {redact_secrets(str(exc), secrets)}"
        logger.error(msg)
        print(msg)
        return 1

    send_on_run = bool(exec_cfg.get("send_on_run", True))
    if send_on_run:
        email_service = EmailService(app_cfg)
        ok, status_msg = email_service.send_email(
            sender_email=str(email_cfg["sender"]).strip(),
            receiver_email=[str(r).strip() for r in email_cfg["receivers"]],
            subject=str(email_cfg.get("subject", "Daily Weather & News Briefing")),
            html_body=email_content["html_body"],
            text_body=email_content["text_body"],
            app_password=app_cfg.gmail_app_password,
        )
        if not ok:
            logger.error(status_msg)
            print(f"Email delivery failed: {status_msg}")
            return 1
        logger.info("Email sent successfully.")
    else:
        status_msg = "Skipped sending (execution.send_on_run is false)."

    print("=== Weather Email Agent Execution Summary ===")
    print(f"Location: {matched.display_name}")
    print(
        f"Weather: {current_weather.get('temperature_c')}°C, "
        f"{current_weather.get('condition_text')}, "
        f"Humidity {current_weather.get('humidity_pct')}%, "
        f"Wind {current_weather.get('wind_speed_kmh')} km/h"
    )
    print(f"Indian news articles: {len(indian_articles)}")
    print(f"International news articles: {len(intl_articles)}")
    print(f"Email status: {status_msg}")
    return 0


def main() -> None:
    sys.exit(run_agent())


if __name__ == "__main__":
    main()
