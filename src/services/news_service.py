"""GNews API integration for Indian and international news retrieval."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional
import requests

from src.config import AppConfig
from src.utils.security import redact_secrets


@dataclass
class NewsArticle:
    """Normalized news article from GNews."""

    title: str
    description: str
    source_name: str
    published_at: str
    url: str


class NewsService:
    """Fetches Indian and international headlines from GNews API v4."""

    BASE_URL = "https://gnews.io/api/v4/top-headlines"

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()

    def _fetch_headlines(
        self,
        *,
        lang: str = "en",
        max_articles: int = 2,
        country: Optional[str] = None,
        category: Optional[str] = None,
        seen_urls: Optional[set[str]] = None,
        seen_titles: Optional[set[str]] = None,
    ) -> list[NewsArticle]:
        if not self.config.gnews_api_key:
            raise ValueError("GNEWS_API_KEY is not configured.")

        params: dict[str, Any] = {
            "lang": lang,
            "max": max(max_articles, 1) + 2,  # buffer for deduplication
            "apikey": self.config.gnews_api_key,
        }
        if country:
            params["country"] = country
        if category:
            params["category"] = category

        try:
            resp = requests.get(
                self.BASE_URL,
                params=params,
                timeout=self.config.request_timeout,
            )
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            safe_msg = redact_secrets(str(exc), [self.config.gnews_api_key])
            raise RuntimeError(f"GNews API request failed: {safe_msg}") from exc

        raw_articles = payload.get("articles") or []
        seen_u = seen_urls if seen_urls is not None else set()
        seen_t = seen_titles if seen_titles is not None else set()
        results: list[NewsArticle] = []

        for item in raw_articles:
            title = (item.get("title") or "").strip()
            url = (item.get("url") or "").strip()
            if not title or not url:
                continue
            norm_title = title.lower()
            if url in seen_u or norm_title in seen_t:
                continue
            seen_u.add(url)
            seen_t.add(norm_title)

            source = item.get("source") or {}
            results.append(
                NewsArticle(
                    title=title,
                    description=(item.get("description") or "").strip(),
                    source_name=(source.get("name") or "Unknown").strip(),
                    published_at=(item.get("publishedAt") or "").strip(),
                    url=url,
                )
            )
            if len(results) >= max_articles:
                break

        return results

    def fetch_indian_and_international(
        self,
        *,
        indian_country: str = "in",
        indian_max: int = 2,
        international_category: str = "world",
        international_max: int = 2,
        lang: str = "en",
    ) -> dict[str, list[NewsArticle]]:
        """Fetch Indian and international news without duplicate articles."""
        seen_urls: set[str] = set()
        seen_titles: set[str] = set()

        indian = self._fetch_headlines(
            lang=lang,
            max_articles=indian_max,
            country=indian_country,
            seen_urls=seen_urls,
            seen_titles=seen_titles,
        )
        time.sleep(1.2)
        international = self._fetch_headlines(
            lang=lang,
            max_articles=international_max,
            category=international_category,
            seen_urls=seen_urls,
            seen_titles=seen_titles,
        )
        return {"indian": indian, "international": international}
