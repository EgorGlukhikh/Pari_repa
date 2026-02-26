import enum
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db import Base


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    VERIFIED = "verified"
    FAILED = "failed"


class ContactKind(str, enum.Enum):
    MASKED = "masked"
    REAL = "real"


class ContactSource(str, enum.Enum):
    CARD = "card"
    CALL_CALLBACK = "call_callback"
    MANUAL = "manual"


class CallStatus(str, enum.Enum):
    QUEUED = "queued"
    DIALING = "dialing"
    COMPLETED = "completed"
    FAILED = "failed"


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("source", "source_listing_id", name="uq_source_listing_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(40), index=True)
    source_listing_id: Mapped[str] = mapped_column(String(128), index=True)
    url: Mapped[str] = mapped_column(Text)

    title: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(8), default="RUB")

    city: Mapped[str | None] = mapped_column(String(120), index=True)
    district: Mapped[str | None] = mapped_column(String(120), index=True)
    address: Mapped[str | None] = mapped_column(String(500))
    rooms: Mapped[int | None] = mapped_column(index=True)
    area: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    floor: Mapped[int | None]
    seller_type: Mapped[str | None] = mapped_column(String(64))

    phone_masked: Mapped[str | None] = mapped_column(String(64), index=True)
    phone_real: Mapped[str | None] = mapped_column(String(64), index=True)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus), default=VerificationStatus.PENDING, index=True
    )

    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    photos: Mapped[list["Photo"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", lazy="selectin"
    )
    snapshots: Mapped[list["RawSnapshot"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", lazy="selectin"
    )
    contact_numbers: Mapped[list["ContactNumber"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", lazy="selectin"
    )
    call_attempts: Mapped[list["CallAttempt"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", lazy="selectin"
    )


class Photo(Base):
    __tablename__ = "photos"
    __table_args__ = (
        UniqueConstraint("listing_id", "photo_url", name="uq_listing_photo_url"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    photo_url: Mapped[str] = mapped_column(Text)
    position: Mapped[int | None]
    hash: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    listing: Mapped[Listing] = relationship(back_populates="photos")


class RawSnapshot(Base):
    __tablename__ = "raw_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    listing: Mapped[Listing] = relationship(back_populates="snapshots")


class ContactNumber(Base):
    __tablename__ = "contact_numbers"
    __table_args__ = (
        UniqueConstraint("listing_id", "kind", "phone", name="uq_listing_contact"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    kind: Mapped[ContactKind] = mapped_column(Enum(ContactKind), index=True)
    source: Mapped[ContactSource] = mapped_column(Enum(ContactSource))
    phone: Mapped[str] = mapped_column(String(64), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    listing: Mapped[Listing] = relationship(back_populates="contact_numbers")


class CallAttempt(Base):
    __tablename__ = "call_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    external_call_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    status: Mapped[CallStatus] = mapped_column(Enum(CallStatus), default=CallStatus.QUEUED, index=True)
    dialed_phone: Mapped[str | None] = mapped_column(String(64))
    detected_real_phone: Mapped[str | None] = mapped_column(String(64))
    transcript: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    listing: Mapped[Listing] = relationship(back_populates="call_attempts")

