"""Read feature data from the OLAP `features` schema.

This is the only place that knows the database view/column names. It maps rows
to the shared Pydantic schemas in ai_features.schemas, so every feature
(preview, recommendations, ...) sees the same objects.

Views used:

    features.mv_books
    features.mv_users
    features.mv_user_book_state
    features.mv_book_interactions

Embeddings are opt-in:
    - preview does not need them
    - recommendations do need Book.embedding_representation and
      User.goals_embeddings
"""

from __future__ import annotations

import ast
import json
import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ai_features.db.connection import DatabaseConfigError, get_engine
from ai_features.schemas.book import Book
from ai_features.schemas.enums import InteractionType
from ai_features.schemas.interaction import Interaction
from ai_features.schemas.user import User
from ai_features.schemas.user_book_state import UserBookState

logger = logging.getLogger(__name__)

# Schema-qualified view names. Constants, never user input, so they are safe
# to interpolate into SQL.
BOOKS_VIEW = "features.mv_books"
USERS_VIEW = "features.mv_users"
STATES_VIEW = "features.mv_user_book_state"
INTERACTIONS_VIEW = "features.mv_book_interactions"

# Column names per embedding model. Keeping them in one place lets callers
# choose a model without writing SQL.
BOOK_EMBEDDING_COLUMNS = {
    "minilm": "embedding_representation_minilm",
}
USER_GOAL_EMBEDDING_COLUMNS = {
    "minilm": "goals_embedding_minilm",
}    

# Recommendation code uses mpnet vectors, so mpnet is the default when a
# caller explicitly asks for embeddings.
DEFAULT_EMBEDDING_MODEL = "minilm"


class DatabaseLoadError(Exception):
    """A feature input could not be loaded from the database."""


# ---------------------------------------------------------------------------
# Generic query helper
# ---------------------------------------------------------------------------

def _fetch_all(
    sql: str,
    params: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Run one read-only query and return rows as plain dictionaries."""
    try:
        with get_engine().connect() as connection:
            result = connection.execute(text(sql), params or {})
            return [dict(row) for row in result.mappings().all()]
    except DatabaseConfigError:
        # Keep the specific configuration error type.
        raise
    except SQLAlchemyError as exc:
        # Wrap driver/SQL errors so callers only catch one type.
        raise DatabaseLoadError(f"Database query failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Value normalizers
# ---------------------------------------------------------------------------

def _try_parse_list(value: str) -> Optional[List[Any]]:
    """Parse a string that looks like a JSON or Python list."""
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, list):
        return parsed

    try:
        parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return None
    return list(parsed) if isinstance(parsed, (list, tuple)) else None


def _string_list(value: Any) -> List[str]:
    """Normalize a Postgres text[] / JSON / list string into List[str].

    The exports used different shapes over time (real arrays vs strings like
    "['A', 'B']"). This handles both and removes empty values.
    """
    if value is None:
        return []

    if isinstance(value, str):
        text_value = value.strip()
        if not text_value:
            return []
        parsed = _try_parse_list(text_value)
        items = parsed if parsed is not None else [text_value]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]

    cleaned: List[str] = []
    for item in items:
        if item is None:
            continue
        # \xa0 appears in scraped chapter/topic names; collapse all whitespace.
        text_item = " ".join(str(item).replace("\xa0", " ").split())
        if text_item:
            cleaned.append(text_item)
    return cleaned


def _goal_list(value: Any) -> List[str]:
    """Normalize the single user_goals text into the schema's List[str]."""
    if isinstance(value, str):
        text_value = value.strip()
        if not text_value:
            return []
        parsed = _try_parse_list(text_value)
        if parsed is not None:
            return _string_list(parsed)
        return _string_list([text_value])
    return _string_list(value)


def _float_vector(value: Any) -> Optional[List[float]]:
    """Parse a stored embedding into a list of floats, or None."""
    if value is None:
        return None

    if isinstance(value, str):
        parsed = _try_parse_list(value)
        if parsed is None:
            return None
        value = parsed

    if not isinstance(value, (list, tuple)):
        return None

    try:
        return [float(item) for item in value]
    except (TypeError, ValueError):
        return None


def _rating(value: Any) -> float:
    """Convert avg_rating to the Book schema's required 0..5 float."""
    try:
        rating = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(rating):
        return 0.0
    return min(max(rating, 0.0), 5.0)


def _optional_rating(value: Any) -> Optional[int]:
    """Convert a nullable rating to 1..5 int, or None if invalid."""
    if value is None:
        return None
    try:
        rating = int(value)
    except (TypeError, ValueError):
        return None
    return rating if 1 <= rating <= 5 else None


def _as_datetime(value: Any) -> datetime:
    """Return a timezone-aware datetime (Interaction requires one)."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

    text_value = str(value).strip()
    if text_value.endswith("+00"):  # some old exports use this shape
        text_value += ":00"
    parsed = datetime.fromisoformat(text_value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _embedding_column(mapping: Dict[str, str], model: str) -> str:
    """Validate the model name and return its column."""
    try:
        return mapping[model]
    except KeyError as exc:
        raise ValueError(
            f"Unknown embedding model {model!r}; expected one of {sorted(mapping)}"
        ) from exc


# ---------------------------------------------------------------------------
# Row -> schema mappers
# ---------------------------------------------------------------------------

def _row_to_book(
    row: Dict[str, Any],
    *,
    include_embeddings: bool,
    embedding_model: str,
) -> Book:
    """Map one features.mv_books row to the Book schema."""
    embedding = None
    if include_embeddings:
        column = _embedding_column(BOOK_EMBEDDING_COLUMNS, embedding_model)
        embedding = _float_vector(row.get(column))

    return Book(
        book_id=str(row["book_id"]),
        title=row.get("title"),
        topics=_string_list(row.get("topics")),
        related_subjects=_string_list(row.get("related_subjects")),
        chapters_level_2=_string_list(row.get("chapters_level_2")),
        authors=_string_list(row.get("authors")),
        description=(row.get("description") or "").replace("\xa0", " "),
        # The view column is avg_rating; the schema field is average_rating.
        average_rating=_rating(row.get("avg_rating")),
        # The view has no availability column; every catalog book is available.
        is_available=True,
        # Filled only when the caller asks for embeddings.
        embedding_representation=embedding,
    )


def _preferred_language(value: Any) -> str:
    code = str(value or "en").strip().lower().replace("_", "-")
    if code.startswith("ar"):
        return "ar"
    return "en"


def _row_to_user(
    row: Dict[str, Any],
    *,
    include_embeddings: bool,
    embedding_model: str,
) -> User:
    """Map one features.mv_users row to the User schema."""
    goals_embeddings = None
    if include_embeddings:
        column = _embedding_column(USER_GOAL_EMBEDDING_COLUMNS, embedding_model)
        vector = _float_vector(row.get(column))
        # The schema expects one vector per goal. mv_users has one goal text
        # and one embedding per user, so wrap that single vector in a list.
        goals_embeddings = [vector] if vector is not None else None

    return User(
        # The view column is user_id; the schema field is user_uuid.
        user_uuid=str(row["user_id"]),
        preferred_topics=_string_list(row.get("preferred_topics")),
        favorite_authors=_string_list(row.get("favorite_authors")),
        goals=_goal_list(row.get("goals")),
        goals_embeddings=goals_embeddings,
        preferred_language=_preferred_language(row.get("preferred_language")),
    )


def _row_to_state(row: Dict[str, Any]) -> UserBookState:
    """Map one features.mv_user_book_state row to UserBookState."""
    return UserBookState(
        user_uuid=str(row["user_uuid"]),
        book_id=str(row["book_id"]),
        in_cart=bool(row.get("in_cart")),
        purchased=bool(row.get("purchased")),
        currently_reading=bool(row.get("currently_reading")),
        completed=bool(row.get("completed")),
        wishlist_added=bool(row.get("wishlist_added")),
        rating=_optional_rating(row.get("rating")),
    )


def _row_to_interaction(row: Dict[str, Any]) -> Interaction:
    """Map one features.mv_book_interactions row to Interaction."""
    interaction_type = InteractionType(
        str(row["interaction_type"]).strip().lower()
    )

    rating_value = _optional_rating(row.get("rating_value"))

    # Interaction enforces: RATING must have a rating; others must not.
    if interaction_type == InteractionType.RATING:
        if rating_value is None:
            raise ValueError("RATING interaction without a valid rating_value")
    else:
        rating_value = None

    return Interaction(
        user_uuid=str(row["user_uuid"]),
        book_id=str(row["book_id"]),
        interaction_type=interaction_type,
        timestamp=_as_datetime(row["timestamp"]),
        rating_value=rating_value,
    )


# ---------------------------------------------------------------------------
# Public loaders
# ---------------------------------------------------------------------------

def load_books_from_db(
    *,
    include_embeddings: bool = False,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
) -> Dict[str, Book]:
    """Load the whole catalog, keyed by book_id.

    Preview:   load_books_from_db()
    Recommend: load_books_from_db(include_embeddings=True)

    The catalog is small (10 books), and build_reader_context() needs every
    book referenced by the reader's history, so loading it all is simplest.
    """
    columns = [
        "book_id",
        "title",
        "topics",
        "related_subjects",
        "chapters_level_2",
        "authors",
        "description",
        "avg_rating",
    ]
    if include_embeddings:
        columns.append(_embedding_column(BOOK_EMBEDDING_COLUMNS, embedding_model))

    rows = _fetch_all(f"SELECT {', '.join(columns)} FROM {BOOKS_VIEW}")
    return {
        book.book_id: book
        for book in (
            _row_to_book(
                row,
                include_embeddings=include_embeddings,
                embedding_model=embedding_model,
            )
            for row in rows
        )
    }


def load_users_from_db(
    user_uuid: Optional[str] = None,
    *,
    include_embeddings: bool = False,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
) -> Dict[str, User]:
    """Load reader profiles keyed by user_uuid.

    Without `user_uuid`, every user is returned (the CLI uses this to resolve
    a UUID prefix). With an exact UUID, only that user is fetched.

    Preview:   load_users_from_db()
    Recommend: load_users_from_db(include_embeddings=True)
    """
    columns = ["user_id", "favorite_authors", "preferred_topics", "goals", "preferred_language"]
    if include_embeddings:
        columns.append(
            _embedding_column(USER_GOAL_EMBEDDING_COLUMNS, embedding_model)
        )

    sql = f"SELECT {', '.join(columns)} FROM {USERS_VIEW}"
    params: Dict[str, Any] = {}
    if user_uuid:
        # Compare as lowercased text so a malformed value cannot raise a cast
        # error; an exact match simply returns nothing.
        sql += " WHERE lower(user_id::text) = lower(:user_uuid)"
        params["user_uuid"] = user_uuid.strip()

    rows = _fetch_all(sql, params)
    return {
        user.user_uuid: user
        for user in (
            _row_to_user(
                row,
                include_embeddings=include_embeddings,
                embedding_model=embedding_model,
            )
            for row in rows
        )
    }


def load_states_from_db(
    user_uuid: Optional[str] = None,
) -> List[UserBookState]:
    """Load book states for one reader, or all readers when omitted."""
    sql = f"""
        SELECT user_uuid, book_id, in_cart, purchased, currently_reading,
               completed, wishlist_added, rating
        FROM {STATES_VIEW}
    """
    params: Dict[str, Any] = {}
    if user_uuid:
        sql += " WHERE lower(user_uuid::text) = lower(:user_uuid)"
        params["user_uuid"] = user_uuid.strip()

    rows = _fetch_all(sql, params)
    return [_row_to_state(row) for row in rows]


def load_interactions_from_db(
    user_uuid: Optional[str] = None,
) -> List[Interaction]:
    """Load interactions for one reader, or all readers when omitted.

    Rows with an unknown interaction type (for example a legacy
    wishlist_removed row) are skipped with a warning instead of failing the
    whole feature.
    """
    sql = f"""
        SELECT user_uuid, book_id, interaction_type, timestamp, rating_value
        FROM {INTERACTIONS_VIEW}
    """
    params: Dict[str, Any] = {}
    if user_uuid:
        sql += " WHERE lower(user_uuid::text) = lower(:user_uuid)"
        params["user_uuid"] = user_uuid.strip()
    sql += " ORDER BY timestamp"

    rows = _fetch_all(sql, params)

    interactions: List[Interaction] = []
    for row in rows:
        try:
            interactions.append(_row_to_interaction(row))
        except (ValueError, TypeError, KeyError) as exc:
            logger.warning("Skipping invalid interaction row: %s", exc)
    return interactions


def load_reader_data(
    user_uuid: str,
    *,
    include_embeddings: bool = False,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
) -> tuple[User, List[UserBookState], List[Interaction]]:
    """Load one reader's profile, states, and interactions in one call.

    This is the convenience function an API/Django layer should use.
    """
    users = load_users_from_db(
        user_uuid,
        include_embeddings=include_embeddings,
        embedding_model=embedding_model,
    )
    if not users:
        raise DatabaseLoadError(f"Unknown user_uuid: {user_uuid}")

    # The WHERE clause returns at most one row.
    user = next(iter(users.values()))
    return (
        user,
        load_states_from_db(user.user_uuid),
        load_interactions_from_db(user.user_uuid),
    )


# ---------------------------------------------------------------------------
# Manual check
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Quick read-only check:
    #   python -m ai_features.db.loaders
    print(f"books:        {len(load_books_from_db())}")
    print(f"users:        {len(load_users_from_db())}")
    print(f"states:       {len(load_states_from_db())}")
    print(f"interactions: {len(load_interactions_from_db())}")