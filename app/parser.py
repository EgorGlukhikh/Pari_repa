from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from dateutil import parser as date_parser

from app.schemas import ListingIn, PhotoIn


def _pick(raw: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in raw and raw[key] not in (None, ""):
            return raw[key]
    return None


def _as_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        normalized = str(value).replace(" ", "").replace(",", ".")
        return Decimal(normalized)
    except (InvalidOperation, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(str(value))
    except ValueError:
        return None


def _as_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return date_parser.parse(str(value))
    except (ValueError, TypeError):
        return None


def normalize_listing(raw: dict[str, Any], source: str) -> ListingIn:
    photos_raw = _pick(raw, ["photos", "images", "photo_urls"]) or []
    photos: list[PhotoIn] = []
    for index, item in enumerate(photos_raw):
        if isinstance(item, str):
            photos.append(PhotoIn(photo_url=item, position=index))
            continue
        if isinstance(item, dict) and item.get("photo_url"):
            photos.append(
                PhotoIn(
                    photo_url=item["photo_url"],
                    position=item.get("position", index),
                    hash=item.get("hash"),
                )
            )

    return ListingIn(
        source=source,
        source_listing_id=str(_pick(raw, ["source_listing_id", "id", "external_id"]) or ""),
        url=str(_pick(raw, ["url", "link"]) or ""),
        title=_pick(raw, ["title", "name"]),
        description=_pick(raw, ["description", "body"]),
        price=_as_decimal(_pick(raw, ["price", "cost"])),
        currency=str(_pick(raw, ["currency"]) or "RUB"),
        city=_pick(raw, ["city"]),
        district=_pick(raw, ["district", "area_name"]),
        address=_pick(raw, ["address"]),
        rooms=_as_int(_pick(raw, ["rooms"])),
        area=_as_decimal(_pick(raw, ["area", "square"])),
        floor=_as_int(_pick(raw, ["floor"])),
        seller_type=_pick(raw, ["seller_type", "owner_type"]),
        phone_masked=_pick(raw, ["phone_masked", "masked_phone"]),
        published_at=_as_datetime(_pick(raw, ["published_at"])),
        source_updated_at=_as_datetime(_pick(raw, ["updated_at", "source_updated_at"])),
        photos=photos,
        raw_payload=raw,
    )

