"""Django bridge for the personalized-preview branch.

Builds the reader preview context from the same Django data the
recommendation engine uses and delegates generation/caching to
``ai_features.personalized_preview``. LLM configuration is optional: when it
is missing/unavailable callers get a stable ``PreviewUnavailable`` error and
the storefront simply hides the personal preview.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from django.conf import settings

from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.recommendations.cache import DjangoCacheAdapter
from apps.recommendations.data import (
    ensure_repo_root_on_path,
    load_reader_data,
    preference_language,
)

logger = logging.getLogger(__name__)

MAX_LANGUAGE_LENGTH = 64


class PreviewError(Exception):
    """Base error for personalized preview requests."""


class PreviewInputError(PreviewError):
    """Invalid language / input supplied by the caller."""


class PreviewBookNotFound(PreviewError):
    """The requested catalog book does not exist."""


class PreviewUnavailable(PreviewError):
    """The personalized preview backend is disabled or failed."""


@dataclass
class PreviewBundle:
    book: Book
    preview: str
    language: str


def _run_personalized_preview(request, *, user_id: str, book_id: str) -> str:
    """Import and execute the branch service (kept separate for mocking)."""
    ensure_repo_root_on_path()
    from ai_features.llm.client import get_llm_client
    from ai_features.personalized_preview.service import (
        PersonalizedPreviewService,
    )

    service = PersonalizedPreviewService(
        client=get_llm_client(),
        cache=DjangoCacheAdapter(),
    )
    return service.generate_preview(
        request,
        user_id=user_id,
        book_id=book_id,
    )


def generate_personalized_preview(
    user,
    book_id,
    language: Optional[str] = None,
) -> PreviewBundle:
    if not getattr(settings, "PERSONALIZED_PREVIEW_ENABLED", True):
        raise PreviewUnavailable("Personalized previews are disabled.")

    book = Book.objects.filter(pk=book_id, status=BookStatus.PUBLISHED).first()
    if book is None:
        raise PreviewBookNotFound("Book not found.")

    reader = load_reader_data(user)
    target = reader.books.get(str(book.pk))
    if target is None:
        raise PreviewBookNotFound("Book not found.")

    chosen_language = (
        language
        if language is not None and str(language).strip()
        else preference_language(reader.preferences)
    )
    chosen_language = str(chosen_language).strip()
    if not chosen_language:
        chosen_language = "English"
    if len(chosen_language) > MAX_LANGUAGE_LENGTH:
        raise PreviewInputError(
            f"Language must be {MAX_LANGUAGE_LENGTH} characters or fewer."
        )

    ensure_repo_root_on_path()
    try:
        from ai_features.personalized_preview.context_builder import (
            build_reader_context,
        )
        from ai_features.personalized_preview.schemas import PreviewRequest

        reader_context = build_reader_context(
            reader.user_schema,
            list(reader.states.values()),
            reader.interactions,
            reader.books,
            exclude_book_id=str(book.pk),
        )
        request = PreviewRequest(
            language=chosen_language,
            book_title=book.title,
            book_description=book.description or "",
            book_topics=list(target.topics),
            book_related_subjects=list(target.related_subjects),
            book_chapters_level2=list(target.chapters_level_2),
            reader_context=reader_context,
        )
    except Exception as exc:  # noqa: BLE001 - dependencies / data issues
        logger.warning(
            "Personalized preview context failed (%s)", type(exc).__name__
        )
        raise PreviewUnavailable(
            "Personalized previews are temporarily unavailable."
        ) from exc

    try:
        preview = _run_personalized_preview(
            request,
            user_id=str(user.pk),
            book_id=str(book.pk),
        )
    except PreviewError:
        raise
    except Exception as exc:  # noqa: BLE001 - LLM/optional deps unavailable
        logger.warning(
            "Personalized preview backend failed (%s)", type(exc).__name__
        )
        raise PreviewUnavailable(
            "Personalized previews are temporarily unavailable."
        ) from exc

    return PreviewBundle(
        book=book,
        preview=(preview or "").strip(),
        language=chosen_language,
    )
