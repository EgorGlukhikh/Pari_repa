from datetime import datetime, timezone

from sqlalchemy import select

from app.adapters.call_provider import get_call_provider
from app.adapters.factory import get_source_adapter
from app.config import get_settings
from app.db import SessionLocal
from app.models import CallStatus, Listing, VerificationStatus
from app.parser import normalize_listing
from app.repository import create_call_attempt, upsert_listing


def crawl_source_task(*, source: str, seed_url: str | None = None, geo: str | None = None, limit: int = 50) -> dict:
    adapter = get_source_adapter(source=source, seed_url=seed_url)
    raw_rows = adapter.fetch_listings(limit=limit, geo=geo)

    saved = 0
    with SessionLocal() as db:
        for raw_row in raw_rows:
            normalized = normalize_listing(raw_row, source=source)
            if not normalized.source_listing_id or not normalized.url:
                continue
            upsert_listing(db, normalized)
            saved += 1

    return {
        "source": source,
        "fetched": len(raw_rows),
        "saved": saved,
        "geo": geo,
    }


def refresh_listing_task(*, listing_id: int) -> dict:
    with SessionLocal() as db:
        listing = db.scalar(select(Listing).where(Listing.id == listing_id))
        if not listing:
            return {"updated": False, "reason": "listing_not_found", "listing_id": listing_id}

        adapter = get_source_adapter(source=listing.source)
        raw = adapter.fetch_listing(url=listing.url, source_listing_id=listing.source_listing_id)
        if not raw:
            return {"updated": False, "reason": "source_empty", "listing_id": listing_id}

        normalized = normalize_listing(raw, source=listing.source)
        updated = upsert_listing(db, normalized)
        return {"updated": True, "listing_id": updated.id}


def verify_listing_call_task(*, listing_id: int) -> dict:
    settings = get_settings()
    with SessionLocal() as db:
        listing = db.scalar(select(Listing).where(Listing.id == listing_id))
        if not listing:
            return {"queued": False, "reason": "listing_not_found", "listing_id": listing_id}
        if not listing.phone_masked:
            listing.verification_status = VerificationStatus.FAILED
            db.commit()
            return {"queued": False, "reason": "masked_phone_missing", "listing_id": listing_id}

        provider = get_call_provider(settings.call_provider)
        attempt = create_call_attempt(db, listing=listing, provider=settings.call_provider)

        try:
            result = provider.place_probe_call(
                masked_phone=listing.phone_masked,
                caller_id=settings.caller_id,
                listing_id=listing.id,
            )
            attempt.external_call_id = result.external_call_id
            attempt.status = CallStatus.DIALING
            listing.verification_status = VerificationStatus.IN_PROGRESS
            db.commit()
        except Exception as exc:
            attempt.status = CallStatus.FAILED
            attempt.error = str(exc)
            attempt.completed_at = datetime.now(tz=timezone.utc)
            listing.verification_status = VerificationStatus.FAILED
            db.commit()
            return {"queued": False, "reason": "provider_error", "listing_id": listing_id}

    return {"queued": True, "listing_id": listing_id}

