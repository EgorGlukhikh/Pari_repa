from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.models import VerificationStatus


class PhotoIn(BaseModel):
    photo_url: str
    position: int | None = None
    hash: str | None = None


class ListingIn(BaseModel):
    source: str
    source_listing_id: str
    url: str
    title: str | None = None
    description: str | None = None
    price: Decimal | None = None
    currency: str = "RUB"
    city: str | None = None
    district: str | None = None
    address: str | None = None
    rooms: int | None = None
    area: Decimal | None = None
    floor: int | None = None
    seller_type: str | None = None
    phone_masked: str | None = None
    published_at: datetime | None = None
    source_updated_at: datetime | None = None
    photos: list[PhotoIn] = Field(default_factory=list)
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class BulkIngestRequest(BaseModel):
    listings: list[ListingIn]


class ListingOut(BaseModel):
    id: int
    source: str
    source_listing_id: str
    url: str
    title: str | None
    price: Decimal | None
    currency: str
    city: str | None
    district: str | None
    address: str | None
    rooms: int | None
    area: Decimal | None
    floor: int | None
    seller_type: str | None
    phone_masked: str | None
    phone_real: str | None
    verification_status: VerificationStatus
    source_updated_at: datetime | None
    updated_at: datetime

    class Config:
        from_attributes = True


class CrawlJobIn(BaseModel):
    source: str = "mock"
    seed_url: str | None = None
    geo: str | None = None
    limit: int = Field(default=50, ge=1, le=300)


class JobQueuedOut(BaseModel):
    job_id: str
    queue: str
    status: str


class JobStatusOut(BaseModel):
    id: str
    status: str
    enqueued_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    result: Any = None
    error: str | None = None


class CallWebhookIn(BaseModel):
    call_id: str
    status: str
    listing_id: int | None = None
    masked_phone: str | None = None
    real_phone: str | None = None
    transcript: str | None = None
    error: str | None = None
    event_at: datetime | None = None


class ReportRow(BaseModel):
    listing_id: int
    source: str
    city: str | None
    district: str | None
    address: str | None
    price: Decimal | None
    rooms: int | None
    area: Decimal | None
    phone_masked: str | None
    phone_real: str | None
    verification_status: VerificationStatus
    updated_at: datetime

