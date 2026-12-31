"""Validation and persistence for reading progress and bookmarks."""

import math
import uuid

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.reading.models import Bookmark, ReadingProgress

MAX_PAGE = 100000
MAX_PROGRESS_BPS = 10000


class InvalidReadingData(ValueError):
    pass


def normalize_locator(locator):
    """Validate a PDF locator: `{page, offsetRatio?}` and return a clean dict."""
    if locator is None:
        raise InvalidReadingData("A reading location is required.")
    if not isinstance(locator, dict):
        locator = {
            "page": getattr(locator, "page", None),
            "offset_ratio": getattr(locator, "offset_ratio", None),
            "offsetRatio": getattr(locator, "offset_ratio", None),
        }
    page = locator.get("page")
    if isinstance(page, bool) or not isinstance(page, int):
        raise InvalidReadingData("Page must be a positive whole number.")
    if page < 1 or page > MAX_PAGE:
        raise InvalidReadingData(f"Page must be between 1 and {MAX_PAGE}.")

    raw_ratio = locator.get("offsetRatio", locator.get("offset_ratio"))
    clean = {"page": page}
    if raw_ratio is not None:
        if isinstance(raw_ratio, bool) or not isinstance(raw_ratio, (int, float)):
            raise InvalidReadingData("offsetRatio must be a number between 0 and 1.")
        ratio = float(raw_ratio)
        if not math.isfinite(ratio) or ratio < 0 or ratio > 1:
            raise InvalidReadingData("offsetRatio must be between 0 and 1.")
        clean["offsetRatio"] = round(ratio, 4)
    return clean


def validate_progress_bps(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidReadingData("progressBps must be a whole number.")
    if value < 0 or value > MAX_PROGRESS_BPS:
        raise InvalidReadingData(f"progressBps must be between 0 and {MAX_PROGRESS_BPS}.")
    return value


def save_reading_progress(user, asset, locator, progress_bps):
    """Atomically upsert progress for `(user, asset)`; server time is authoritative."""
    clean_locator = normalize_locator(locator)
    bps = validate_progress_bps(progress_bps)
    defaults = {
        "book_id": asset.book_id,
        "locator": clean_locator,
        "progress_bps": bps,
        "last_read_at": timezone.now(),
    }
    for attempt in range(2):
        try:
            with transaction.atomic():
                progress, _created = ReadingProgress.objects.update_or_create(
                    user=user, asset=asset, defaults=defaults
                )
            return progress
        except IntegrityError:
            if attempt == 1:
                raise
    raise RuntimeError("unreachable")


def create_bookmark(user, asset, locator, label=""):
    clean_locator = normalize_locator(locator)
    text = (label or "").strip()
    if len(text) > 255:
        raise InvalidReadingData("Bookmark label must be 255 characters or fewer.")
    return Bookmark.objects.create(
        user=user,
        book=asset.book,
        asset=asset,
        locator=clean_locator,
        label=text,
    )


def delete_bookmark(user, bookmark_id):
    try:
        parsed = uuid.UUID(str(bookmark_id))
    except (TypeError, ValueError, AttributeError):
        return False
    deleted, _ = Bookmark.objects.filter(user=user, pk=parsed).delete()
    return deleted > 0
