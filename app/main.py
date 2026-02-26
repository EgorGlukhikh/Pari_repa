import csv
import io
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import Response
from redis.exceptions import RedisError
from rq.job import Job
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, engine, get_db
from app.models import (
    CallAttempt,
    CallStatus,
    ContactKind,
    ContactSource,
    Listing,
    VerificationStatus,
)
from app.queueing import enqueue_crawl, enqueue_refresh, enqueue_verify, get_queue, get_redis
from app.repository import save_contact_number, upsert_listing
from app.schemas import (
    BulkIngestRequest,
    CallWebhookIn,
    CrawlJobIn,
    JobQueuedOut,
    JobStatusOut,
    ListingIn,
    ListingOut,
    ReportRow,
)

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health() -> dict:
    db_ok = True
    redis_ok = True
    try:
        with engine.connect():
            pass
    except Exception:
        db_ok = False
    try:
        get_redis().ping()
    except RedisError:
        redis_ok = False
    return {"status": "ok" if db_ok and redis_ok else "degraded", "db": db_ok, "redis": redis_ok}


@app.post("/ingest/listing", response_model=ListingOut)
def ingest_listing(payload: ListingIn, db: Session = Depends(get_db)) -> Listing:
    if not payload.source_listing_id or not payload.url:
        raise HTTPException(status_code=400, detail="source_listing_id and url are required")
    return upsert_listing(db, payload)


@app.post("/ingest/listings/bulk")
def ingest_bulk(payload: BulkIngestRequest, db: Session = Depends(get_db)) -> dict:
    saved_ids: list[int] = []
    for listing in payload.listings:
        if not listing.source_listing_id or not listing.url:
            continue
        saved = upsert_listing(db, listing)
        saved_ids.append(saved.id)
    return {"saved_count": len(saved_ids), "listing_ids": saved_ids}


@app.get("/listings", response_model=list[ListingOut])
def get_listings(
    db: Session = Depends(get_db),
    source: str | None = None,
    city: str | None = None,
    district: str | None = None,
    rooms: int | None = None,
    verified_only: bool = False,
    min_price: Decimal | None = Query(default=None),
    max_price: Decimal | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Listing]:
    stmt = select(Listing)
    conditions = []
    if source:
        conditions.append(Listing.source == source)
    if city:
        conditions.append(Listing.city == city)
    if district:
        conditions.append(Listing.district == district)
    if rooms is not None:
        conditions.append(Listing.rooms == rooms)
    if min_price is not None:
        conditions.append(Listing.price >= min_price)
    if max_price is not None:
        conditions.append(Listing.price <= max_price)
    if verified_only:
        conditions.append(Listing.verification_status == VerificationStatus.VERIFIED)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    stmt = stmt.order_by(Listing.updated_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


@app.post("/jobs/crawl", response_model=JobQueuedOut)
def queue_crawl_job(payload: CrawlJobIn) -> JobQueuedOut:
    job = enqueue_crawl(payload)
    return JobQueuedOut(job_id=job.id, queue=job.origin, status="queued")


@app.post("/jobs/refresh/{listing_id}", response_model=JobQueuedOut)
def queue_refresh_job(listing_id: int) -> JobQueuedOut:
    job = enqueue_refresh(listing_id)
    return JobQueuedOut(job_id=job.id, queue=job.origin, status="queued")


@app.post("/jobs/verify/{listing_id}", response_model=JobQueuedOut)
def queue_verify_job(listing_id: int) -> JobQueuedOut:
    job = enqueue_verify(listing_id)
    return JobQueuedOut(job_id=job.id, queue=job.origin, status="queued")


@app.get("/jobs/{job_id}", response_model=JobStatusOut)
def get_job(job_id: str) -> JobStatusOut:
    try:
        job = Job.fetch(job_id, connection=get_redis())
    except Exception as exc:
        raise HTTPException(status_code=404, detail="job not found") from exc

    status = job.get_status(refresh=True)
    error_text = None
    if status == "failed":
        error_text = str(job.exc_info) if job.exc_info else "job failed"

    return JobStatusOut(
        id=job.id,
        status=status,
        enqueued_at=job.enqueued_at,
        started_at=job.started_at,
        ended_at=job.ended_at,
        result=job.result,
        error=error_text,
    )


@app.post("/webhooks/calls")
def call_webhook(payload: CallWebhookIn, db: Session = Depends(get_db)) -> dict:
    attempt = db.scalar(select(CallAttempt).where(CallAttempt.external_call_id == payload.call_id))
    if not attempt and payload.listing_id is not None:
        attempt = db.scalar(
            select(CallAttempt)
            .where(CallAttempt.listing_id == payload.listing_id)
            .order_by(CallAttempt.created_at.desc())
        )

    if not attempt:
        raise HTTPException(status_code=404, detail="call attempt not found")

    listing = db.scalar(select(Listing).where(Listing.id == attempt.listing_id))
    if not listing:
        raise HTTPException(status_code=404, detail="listing not found")

    status_map = {
        "queued": CallStatus.QUEUED,
        "dialing": CallStatus.DIALING,
        "completed": CallStatus.COMPLETED,
        "failed": CallStatus.FAILED,
    }
    new_status = status_map.get(payload.status.lower())
    if new_status:
        attempt.status = new_status

    if payload.transcript:
        attempt.transcript = payload.transcript
    if payload.error:
        attempt.error = payload.error

    if payload.real_phone:
        listing.phone_real = payload.real_phone
        listing.phone_verified_at = payload.event_at or datetime.now(tz=timezone.utc)
        listing.verification_status = VerificationStatus.VERIFIED
        attempt.detected_real_phone = payload.real_phone
        save_contact_number(
            db,
            listing=listing,
            kind=ContactKind.REAL,
            source=ContactSource.CALL_CALLBACK,
            phone=payload.real_phone,
        )
    elif payload.status.lower() == "failed":
        listing.verification_status = VerificationStatus.FAILED

    if payload.status.lower() in {"completed", "failed"}:
        attempt.completed_at = payload.event_at or datetime.now(tz=timezone.utc)

    db.commit()
    return {
        "updated": True,
        "listing_id": listing.id,
        "verification_status": listing.verification_status.value,
    }


def _query_report_rows(
    db: Session,
    *,
    source: str | None = None,
    city: str | None = None,
    district: str | None = None,
    rooms: int | None = None,
    verified_only: bool = False,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    limit: int = 5000,
) -> list[Listing]:
    stmt = select(Listing)
    conditions = []
    if source:
        conditions.append(Listing.source == source)
    if city:
        conditions.append(Listing.city == city)
    if district:
        conditions.append(Listing.district == district)
    if rooms is not None:
        conditions.append(Listing.rooms == rooms)
    if min_price is not None:
        conditions.append(Listing.price >= min_price)
    if max_price is not None:
        conditions.append(Listing.price <= max_price)
    if verified_only:
        conditions.append(Listing.verification_status == VerificationStatus.VERIFIED)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    stmt = stmt.order_by(Listing.updated_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())


@app.get("/reports/listings", response_model=list[ReportRow])
def report_listings(
    db: Session = Depends(get_db),
    source: str | None = None,
    city: str | None = None,
    district: str | None = None,
    rooms: int | None = None,
    verified_only: bool = False,
    min_price: Decimal | None = Query(default=None),
    max_price: Decimal | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=10000),
) -> list[ReportRow]:
    rows = _query_report_rows(
        db,
        source=source,
        city=city,
        district=district,
        rooms=rooms,
        verified_only=verified_only,
        min_price=min_price,
        max_price=max_price,
        limit=limit,
    )
    return [
        ReportRow(
            listing_id=row.id,
            source=row.source,
            city=row.city,
            district=row.district,
            address=row.address,
            price=row.price,
            rooms=row.rooms,
            area=row.area,
            phone_masked=row.phone_masked,
            phone_real=row.phone_real,
            verification_status=row.verification_status,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@app.get("/reports/listings.csv")
def report_listings_csv(
    db: Session = Depends(get_db),
    source: str | None = None,
    city: str | None = None,
    district: str | None = None,
    rooms: int | None = None,
    verified_only: bool = False,
    min_price: Decimal | None = Query(default=None),
    max_price: Decimal | None = Query(default=None),
    limit: int = Query(default=5000, ge=1, le=20000),
) -> Response:
    rows = _query_report_rows(
        db,
        source=source,
        city=city,
        district=district,
        rooms=rooms,
        verified_only=verified_only,
        min_price=min_price,
        max_price=max_price,
        limit=limit,
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "listing_id",
            "source",
            "city",
            "district",
            "address",
            "price",
            "rooms",
            "area",
            "phone_masked",
            "phone_real",
            "verification_status",
            "updated_at",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row.id,
                row.source,
                row.city,
                row.district,
                row.address,
                row.price,
                row.rooms,
                row.area,
                row.phone_masked,
                row.phone_real,
                row.verification_status.value,
                row.updated_at.isoformat() if row.updated_at else "",
            ]
        )

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=listings_report.csv"},
    )

