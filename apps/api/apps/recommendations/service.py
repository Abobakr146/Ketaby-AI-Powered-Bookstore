"""Django service layer for the recommendation engine branch.

Loads reader data from Django (see ``data.py``), runs the pipeline in
``recommendation_system`` (same engine/config as the remote branch), caches
results through Django's cache, and exposes small payloads for GraphQL.
"""

from __future__ import annotations

import logging
import random
import zlib
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from django.conf import settings

from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.recommendations.cache import DjangoCacheAdapter
from apps.recommendations.data import (
    ReaderData,
    data_fingerprint,
    ensure_repo_root_on_path,
    load_reader_data,
)

logger = logging.getLogger(__name__)

DEFAULT_LIMIT = 6
MAX_LIMIT = 50


class RecommendationError(Exception):
    """Base error for recommendation requests."""


class RecommendationInputError(RecommendationError):
    """The caller supplied an invalid limit or book id."""


class RecommendationUnavailable(RecommendationError):
    """The recommendation backend is disabled or failed."""


class RecommendationNotFound(RecommendationError):
    """The requested catalog book does not exist."""


@dataclass
class RecommendationBundle:
    result: Any  # ai_features.schemas.recommendation.RecommendationResult
    reader: ReaderData
    catalog_version: str

    def book_model(self, engine_book_id: str) -> Optional[Book]:
        return self.reader.book_models.get(str(engine_book_id))

    def book_schema(self, engine_book_id: str):
        return self.reader.books.get(str(engine_book_id))


@dataclass
class ExplanationBundle:
    book: Book
    source: Optional[str]
    reasons: List[Any]
    explanation: str
    item: Any = None


def _load_engine():
    """Import the branch engine lazily (keeps Django startup light)."""
    ensure_repo_root_on_path()
    from recommendation_system.config.recommendation_config import (
        RecommendationConfig,
    )
    from recommendation_system.recommendation_service import (
        RecommendationService,
    )

    return RecommendationConfig, RecommendationService


def _validate_limit(limit) -> int:
    if isinstance(limit, bool):
        raise RecommendationInputError("Limit must be a whole number.")
    try:
        parsed = int(limit)
    except (TypeError, ValueError) as exc:
        raise RecommendationInputError("Limit must be a whole number.") from exc
    if parsed < 1:
        raise RecommendationInputError("Limit must be at least 1.")
    return min(parsed, MAX_LIMIT)


def _run_recommendation_engine(
    *,
    reader: ReaderData,
    catalog_books: List[Any],
    limit: int,
    catalog_version: str,
):
    RecommendationConfig, RecommendationService = _load_engine()
    config = RecommendationConfig()
    service = RecommendationService(
        cache=DjangoCacheAdapter(),
        config=config,
    )
    interacted_books = reader.interacted_books()
    # The last-resort random tier (and tie-breaking) becomes reproducible for
    # a fixed reader/catalog snapshot; cached results are reused until data
    # changes anyway.
    seed = zlib.crc32(
        f"{reader.user_schema.user_uuid}:{catalog_version}".encode("utf-8")
    )
    return service.get_recommendations(
        user=reader.user_schema,
        user_interactions=reader.interactions,
        interacted_books=interacted_books,
        catalog_books=catalog_books,
        user_book_states=reader.states,
        limit=min(limit, config.max_recommendation_limit),
        rng=random.Random(seed),
        catalog_version=catalog_version,
    )


def get_recommendations(user, limit: int = DEFAULT_LIMIT) -> RecommendationBundle:
    """Return ranked recommendations for a signed-in reader."""
    if not getattr(settings, "RECOMMENDATIONS_ENABLED", True):
        raise RecommendationUnavailable("Recommendations are disabled.")
    limit = _validate_limit(limit)
    reader = load_reader_data(user)
    catalog_version = data_fingerprint(reader)
    catalog_books = reader.catalog_books()
    try:
        result = _run_recommendation_engine(
            reader=reader,
            catalog_books=catalog_books,
            limit=limit,
            catalog_version=catalog_version,
        )
    except RecommendationError:
        raise
    except Exception as exc:  # noqa: BLE001 - map backend failures safely
        logger.warning(
            "Recommendation engine failed (%s)", type(exc).__name__
        )
        raise RecommendationUnavailable(
            "Recommendations are temporarily unavailable."
        ) from exc
    return RecommendationBundle(
        result=result,
        reader=reader,
        catalog_version=catalog_version,
    )


def _join(items: List[str]) -> str:
    items = [str(item) for item in items if item]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def fallback_explanation(reasons: List[Any]) -> str:
    """Deterministic English explanation used when the LLM is unavailable.

    Mirrors the branch's WhyRecommendedService fallback: it uses ONLY the
    structured reasons, never the book description or internal scores.
    """
    clauses: List[str] = []
    for reason in reasons:
        topics = list(getattr(reason, "matched_topics", []) or []) + list(
            getattr(reason, "matched_related_subjects", []) or []
        )
        if topics:
            clauses.append(f"it covers {_join(topics[:3])}")
        authors = getattr(reason, "matched_authors", []) or []
        if authors:
            clauses.append(f"it is written by {_join(authors[:3])}")
        goals = getattr(reason, "matched_goals", []) or []
        if goals:
            clauses.append(
                f"it supports your goal of {_join(goals[:2])}"
            )
        related_title = getattr(reason, "related_book_title", None)
        if related_title:
            clauses.append(f"it is similar to {related_title}")
        if getattr(reason, "rating_score", None) is not None:
            clauses.append("other readers rate it highly")

    unique: List[str] = []
    for clause in clauses:
        if clause not in unique:
            unique.append(clause)
    if not unique:
        return "This book matches your reading profile."
    return f"We think you will enjoy this book because {_join(unique)}."


def _run_why_explanation(user_id: str, book_id: str, reasons: List[Any]) -> str:
    ensure_repo_root_on_path()
    from ai_features.llm.client import get_llm_client
    from recommendation_system.why_recommended.service import (
        WhyRecommendedService,
    )

    service = WhyRecommendedService(client=get_llm_client())
    return service.explain(user_id, book_id, reasons)


def explain_recommendation(user, book_id) -> ExplanationBundle:
    """Return structured reasons + a readable explanation for one book."""
    book = Book.objects.filter(pk=book_id, status=BookStatus.PUBLISHED).first()
    if book is None:
        raise RecommendationNotFound("Book not found.")

    bundle = get_recommendations(user, limit=MAX_LIMIT)
    target_id = str(book.pk)
    item = next(
        (
            candidate
            for candidate in bundle.result.items
            if str(candidate.book_id) == target_id
        ),
        None,
    )
    reasons = list(item.reasons) if item is not None else []
    source = item.source if item is not None else None
    explanation = ""

    if reasons:
        try:
            explanation = _run_why_explanation(
                str(user.pk), target_id, reasons
            ).strip()
        except Exception as exc:  # noqa: BLE001 - LLM/optional deps unavailable
            logger.info(
                "WhyRecommended LLM unavailable; using deterministic fallback (%s)",
                type(exc).__name__,
            )
        if not explanation:
            explanation = fallback_explanation(reasons)

    return ExplanationBundle(
        book=book,
        source=source,
        reasons=reasons,
        explanation=explanation,
        item=item,
    )
