from typing import Any

import requests

from app.adapters.source_base import SourceAdapter


class HttpJsonSourceAdapter(SourceAdapter):
    def __init__(self, seed_url: str) -> None:
        if not seed_url:
            raise ValueError("seed_url is required for source 'http_json'")
        self.seed_url = seed_url

    def fetch_listings(self, *, limit: int, geo: str | None) -> list[dict[str, Any]]:
        response = requests.get(self.seed_url, timeout=25)
        response.raise_for_status()
        payload = response.json()

        rows: list[dict[str, Any]]
        if isinstance(payload, list):
            rows = payload
        elif isinstance(payload, dict) and isinstance(payload.get("listings"), list):
            rows = payload["listings"]
        else:
            rows = []

        if geo:
            rows = [item for item in rows if str(item.get("city", "")).lower() == geo.lower()]
        return rows[:limit]

    def fetch_listing(self, *, url: str, source_listing_id: str | None = None) -> dict[str, Any] | None:
        response = requests.get(url, timeout=25)
        response.raise_for_status()
        payload: Any = response.json()
        if isinstance(payload, list):
            return payload[0] if payload else None
        if isinstance(payload, dict):
            return payload
        return None

