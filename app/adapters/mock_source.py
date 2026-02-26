from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from app.adapters.source_base import SourceAdapter


class MockSourceAdapter(SourceAdapter):
    def __init__(self, seed_url: str | None = None) -> None:
        self.seed_url = seed_url

    def fetch_listings(self, *, limit: int, geo: str | None) -> list[dict[str, Any]]:
        city = geo or "Москва"
        now = datetime.now(tz=timezone.utc)
        rows: list[dict[str, Any]] = []
        for idx in range(limit):
            listing_id = f"mock-{idx + 1}"
            rows.append(
                {
                    "id": listing_id,
                    "url": f"https://example.local/listing/{listing_id}",
                    "title": f"{idx % 3 + 1}-к квартира, {city}",
                    "description": "Тестовый объект для MVP-пайплайна.",
                    "price": str(Decimal("7300000.00") + Decimal(idx * 150000)),
                    "currency": "RUB",
                    "city": city,
                    "district": "ЦАО" if idx % 2 == 0 else "САО",
                    "address": f"{city}, ул. Примерная, {idx + 10}",
                    "rooms": idx % 3 + 1,
                    "area": str(Decimal("35.5") + Decimal(idx)),
                    "floor": idx % 18 + 1,
                    "seller_type": "agent" if idx % 2 == 0 else "owner",
                    "phone_masked": "+7 (900) ***-**-**",
                    "published_at": (now - timedelta(days=idx % 7)).isoformat(),
                    "updated_at": now.isoformat(),
                    "photos": [
                        f"https://img.example.local/{listing_id}/1.jpg",
                        f"https://img.example.local/{listing_id}/2.jpg",
                    ],
                }
            )
        return rows

    def fetch_listing(self, *, url: str, source_listing_id: str | None = None) -> dict[str, Any] | None:
        listing_id = source_listing_id or url.rstrip("/").split("/")[-1]
        result = self.fetch_listings(limit=1, geo=None)[0]
        result["id"] = listing_id
        result["url"] = url
        return result

