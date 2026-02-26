from app.adapters.http_json_source import HttpJsonSourceAdapter
from app.adapters.mock_source import MockSourceAdapter
from app.adapters.source_base import SourceAdapter


def get_source_adapter(source: str, seed_url: str | None = None) -> SourceAdapter:
    source_normalized = source.strip().lower()
    if source_normalized == "mock":
        return MockSourceAdapter(seed_url=seed_url)
    if source_normalized == "http_json":
        return HttpJsonSourceAdapter(seed_url=seed_url or "")
    raise ValueError(f"Unsupported source: {source}")

