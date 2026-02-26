from datetime import datetime, timezone

from sqlalchemy import and_, delete, select
from sqlalchemy.orm import Session

from app.models import (
    CallAttempt,
    CallStatus,
    ContactKind,
    ContactNumber,
    ContactSource,
    Listing,
    Photo,
    RawSnapshot,
    VerificationStatus,
)
from app.schemas import ListingIn


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def save_contact_number(
    db: Session,
    *,
    listing: Listing,
    kind: ContactKind,
    source: ContactSource,
    phone: str,
) -> None:
    existing = db.scalar(
        select(ContactNumber).where(
            and_(
                ContactNumber.listing_id == listing.id,
                ContactNumber.kind == kind,
                ContactNumber.phone == phone,
            )
        )
    )
    if existing:
        return
    db.add(
        ContactNumber(
            listing_id=listing.id,
            kind=kind,
            source=source,
            phone=phone,
        )
    )


def upsert_listing(db: Session, payload: ListingIn) -> Listing:
    listing = db.scalar(
        select(Listing).where(
            and_(
                Listing.source == payload.source,
                Listing.source_listing_id == payload.source_listing_id,
            )
        )
    )

    if not listing:
        listing = Listing(
            source=payload.source,
            source_listing_id=payload.source_listing_id,
            url=payload.url,
        )
        db.add(listing)
        db.flush()

    listing.url = payload.url
    listing.title = payload.title
    listing.description = payload.description
    listing.price = payload.price
    listing.currency = payload.currency
    listing.city = payload.city
    listing.district = payload.district
    listing.address = payload.address
    listing.rooms = payload.rooms
    listing.area = payload.area
    listing.floor = payload.floor
    listing.seller_type = payload.seller_type
    listing.published_at = payload.published_at
    listing.source_updated_at = payload.source_updated_at
    listing.last_seen_at = _utcnow()

    if payload.phone_masked:
        listing.phone_masked = payload.phone_masked
        save_contact_number(
            db,
            listing=listing,
            kind=ContactKind.MASKED,
            source=ContactSource.CARD,
            phone=payload.phone_masked,
        )

    db.execute(delete(Photo).where(Photo.listing_id == listing.id))
    for photo in payload.photos:
        db.add(
            Photo(
                listing_id=listing.id,
                photo_url=photo.photo_url,
                position=photo.position,
                hash=photo.hash,
            )
        )

    db.add(
        RawSnapshot(
            listing_id=listing.id,
            payload=payload.raw_payload,
        )
    )

    db.commit()
    db.refresh(listing)
    return listing


def create_call_attempt(db: Session, listing: Listing, provider: str) -> CallAttempt:
    attempt = CallAttempt(
        listing_id=listing.id,
        provider=provider,
        status=CallStatus.QUEUED,
        dialed_phone=listing.phone_masked,
    )
    listing.verification_status = VerificationStatus.QUEUED
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt

