"""Bridge between the Django catalog and the pgvector semantic-search service.

The embeddings and chunk vectors live in Supabase
(``vector_schema.book_vectors`` + ``public.books``). The Django catalog rows
carry the matching Supabase book id in ``Book.meta_data["source_id"]`` (see
``apps.catalog.importers``), so semantic hits are mapped back to the published
catalog by source id (with a normalized-title fallback).

Heavy ML dependencies (sentence-transformers / torch / pandas) are optional at
Django import time: importing this module never loads a model, and the
semantic-search package is only imported when a search is actually executed.
"""

from __future__ import annotations

import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from apps.catalog.enums import BookStatus
from apps.catalog.models import Book

logger = logging.getLogger(__name__)

DEFAULT_LIMIT = 10
MAX_LIMIT = 50
DEFAULT_SIMILARITY_THRESHOLD = 0.30
MAX_QUERY_LENGTH = 500


class SemanticSearchError(Exception):
    """Base error for semantic search failures."""


class SemanticSearchInputError(SemanticSearchError):
    """The caller supplied an invalid query/limit/threshold."""


class SemanticSearchUnavailable(SemanticSearchError):
    """The semantic-search backend or its data source is unavailable."""


@dataclass(frozen=True)
class SemanticSearchHit:
    book_id: object
    similarity: float
    chunk_title: str = ""
    chunk_text: str = ""


def _ensure_repo_root_on_path():
    """Make ``ai_features.semantic_search`` importable from Django."""
    base_dir = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve().parents[4]))
    repo_root = base_dir.resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    return repo_root


def _run_semantic_search(query, top_k, similarity_threshold):
    """Import and run the standalone service (kept separate for easy mocking)."""
    _ensure_repo_root_on_path()
    from ai_features.semantic_search import search as semantic_search_module

    return semantic_search_module.semantic_search(
        query,
        top_k=top_k,
        similarity_threshold=similarity_threshold,
    )


def _normalize_title(value):
    text = re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold())
    return text.strip()


def _published_books_by_source_and_title():
    books = Book.objects.filter(status=BookStatus.PUBLISHED).only(
        "id", "title", "slug", "meta_data"
    )
    by_source = {}
    by_title = {}
    for book in books:
        meta = book.meta_data or {}
        source_id = meta.get("source_id")
        if source_id is not None and str(source_id).strip():
            by_source[str(source_id).strip()] = book
        title_key = _normalize_title(book.title)
        if title_key:
            by_title.setdefault(title_key, book)
    return by_source, by_title


def _rows_from_result(result):
    """Normalize the service's DataFrame (or list of dicts in tests) to dicts."""
    if result is None:
        return []
    if hasattr(result, "to_dict"):
        try:
            return list(result.to_dict("records"))
        except TypeError:
            pass
    rows = []
    for row in result:
        if isinstance(row, dict):
            rows.append(row)
        elif hasattr(row, "_mapping"):
            rows.append(dict(row._mapping))
        elif hasattr(row, "to_dict"):
            rows.append(row.to_dict())
        elif hasattr(row, "keys"):
            rows.append({key: row[key] for key in row.keys()})
        else:
            rows.append(
                {
                    "book_id": getattr(row, "book_id", None),
                    "book_name": getattr(row, "book_name", None),
                    "chunk_title": getattr(row, "chunk_title", ""),
                    "chunk_text": getattr(row, "chunk_text", ""),
                    "similarity": getattr(row, "similarity", None),
                }
            )
    return rows


def _to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _validate_inputs(query, limit, similarity_threshold):
    if not isinstance(query, str):
        raise SemanticSearchInputError("Enter a search query.")
    query = query.strip()
    if not query:
        raise SemanticSearchInputError("Enter a search query.")
    if len(query) > MAX_QUERY_LENGTH:
        raise SemanticSearchInputError(
            f"Search query must be {MAX_QUERY_LENGTH} characters or fewer."
        )
    try:
        limit = int(limit)
    except (TypeError, ValueError) as exc:
        raise SemanticSearchInputError("Search limit must be a whole number.") from exc
    if limit < 1:
        raise SemanticSearchInputError("Search limit must be at least 1.")
    limit = min(limit, MAX_LIMIT)
    try:
        threshold = float(similarity_threshold)
    except (TypeError, ValueError) as exc:
        raise SemanticSearchInputError(
            "Similarity threshold must be a number."
        ) from exc
    if not 0.0 <= threshold <= 1.0:
        raise SemanticSearchInputError(
            "Similarity threshold must be between 0 and 1."
        )
    return query, limit, threshold


def semantic_search_hits(
    query,
    *,
    limit=DEFAULT_LIMIT,
    similarity_threshold=DEFAULT_SIMILARITY_THRESHOLD,
):
    """Run semantic search and map hits to published Django catalog books."""
    query, limit, similarity_threshold = _validate_inputs(
        query, limit, similarity_threshold
    )

    if not getattr(settings, "SEMANTIC_SEARCH_ENABLED", True):
        raise SemanticSearchUnavailable("Semantic search is disabled.")

    try:
        result = _run_semantic_search(query, limit, similarity_threshold)
    except ImportError as exc:
        logger.warning(
            "Semantic search dependencies are unavailable (%s)", type(exc).__name__
        )
        raise SemanticSearchUnavailable(
            "Semantic search is not available on this server yet."
        ) from exc
    except Exception as exc:  # noqa: BLE001 - map backend failures to a safe API error
        logger.warning("Semantic search backend failed (%s)", type(exc).__name__)
        raise SemanticSearchUnavailable(
            "Semantic search is temporarily unavailable."
        ) from exc

    rows = _rows_from_result(result)
    if not rows:
        return []

    by_source, by_title = _published_books_by_source_and_title()
    hits = []
    seen = set()
    for row in rows:
        try:
            similarity = float(row.get("similarity"))
        except (TypeError, ValueError):
            continue
        if similarity < similarity_threshold:
            continue
        source_id = row.get("book_id")
        book = None
        if source_id is not None:
            book = by_source.get(str(source_id).strip())
        if book is None:
            book = by_title.get(_normalize_title(row.get("book_name")))
        if book is None or book.id in seen:
            continue
        seen.add(book.id)
        hits.append(
            SemanticSearchHit(
                book_id=book.id,
                similarity=similarity,
                chunk_title=str(row.get("chunk_title") or ""),
                chunk_text=str(row.get("chunk_text") or ""),
            )
        )
        if len(hits) >= limit:
            break

    return hits
