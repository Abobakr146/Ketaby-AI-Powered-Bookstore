"""Django bridge for AI-generated review summaries and keyword themes.

Collects a book's *published* Ketaby reviews, fingerprints them so the cache
invalidates automatically when any review changes, and delegates generation
to ``ai_features.reviews_summary.ReviewSummaryService``. The service uses the
shared OpenAI-compatible LLM client when configured and falls back to a
deterministic extractive summary otherwise, so the storefront never breaks
when the AI backend is unavailable.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from django.conf import settings
from django.db.models import Avg, Count

from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

SUMMARY_CACHE_VERSION = "v1"
MAX_REVIEWS_FOR_SUMMARY = 60
MAX_REVIEW_BODY_CHARS = 1500


def _ensure_repo_root_on_path():
    """Make ``ai_features.reviews_summary`` importable from Django."""
    base_dir = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve().parents[3]))
    repo_root = base_dir.resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    return repo_root


def _cache_adapter():
    from apps.recommendations.cache import DjangoCacheAdapter

    return DjangoCacheAdapter(prefix="ketaby:ai:")


def _review_fingerprint(book, published, total, average):
    rows = list(
        published.order_by("id").values_list(
            "id",
            "rating",
            "title",
            "body",
            "status",
            "verified_purchase",
            "updated_at",
        )
    )
    author_names = list(
        book.author.order_by("name").values_list("name", flat=True)
    )
    payload = {
        "version": SUMMARY_CACHE_VERSION,
        "book_id": str(book.pk),
        "title": book.title,
        "authors": author_names,
        "total": total,
        "average": f"{average:.4f}" if average is not None else None,
        "reviews": rows,
    }
    encoded = json.dumps(
        payload, sort_keys=True, default=str, ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:32]


def get_review_summary(book):
    """Return a summary dict for ``book`` or ``None`` when unavailable.

    ``None`` is returned when summaries are disabled or the book has no
    published reviews yet.
    """
    if not getattr(settings, "REVIEW_SUMMARIES_ENABLED", True):
        return None

    published = Review.objects.filter(
        book_id=book.pk, status=ReviewStatus.PUBLISHED
    )
    aggregate = published.aggregate(total=Count("id"), avg=Avg("rating"))
    total = aggregate["total"] or 0
    if total == 0:
        return None
    average = aggregate["avg"]

    fingerprint = _review_fingerprint(book, published, total, average)
    cache_key = (
        f"reviews-summary:{SUMMARY_CACHE_VERSION}:{book.pk}:{fingerprint}"
    )

    rows = list(
        published.order_by("-created_at", "-id")[:MAX_REVIEWS_FOR_SUMMARY].values(
            "id",
            "rating",
            "title",
            "body",
            "verified_purchase",
        )
    )

    _ensure_repo_root_on_path()
    from ai_features.reviews_summary.schemas import SummaryReview
    from ai_features.reviews_summary.service import ReviewSummaryService

    summary_reviews = [
        SummaryReview(
            index=index,
            review_id=str(row["id"]),
            rating=row["rating"],
            title=row["title"] or "",
            body=(row["body"] or "")[:MAX_REVIEW_BODY_CHARS],
            verified_purchase=bool(row["verified_purchase"]),
        )
        for index, row in enumerate(rows, start=1)
    ]
    author_names = [author.name for author in book.author.all()]
    service = ReviewSummaryService(cache=_cache_adapter())
    summary = service.generate_summary(
        cache_key=cache_key,
        book_id=str(book.pk),
        book_title=book.title,
        book_author=", ".join(name for name in author_names if name),
        average_rating=float(average) if average is not None else None,
        total_reviews=total,
        reviews=summary_reviews,
    )
    return summary.model_dump()
