from abc import ABC, abstractmethod
from typing import Any


class SourceAdapter(ABC):
    @abstractmethod
    def fetch_listings(self, *, limit: int, geo: str | None) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def fetch_listing(self, *, url: str, source_listing_id: str | None = None) -> dict[str, Any] | None:
        raise NotImplementedError

