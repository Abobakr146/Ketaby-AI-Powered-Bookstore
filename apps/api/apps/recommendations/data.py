"""Map Django catalog/reader data into the shared AI feature schemas.

The recommendation engine and the personalized preview both consume the
Pydantic contracts in ``ai_features.schemas`` (the same contracts the remote
branches use). This module is the single Django-side loader: preferences,
shelf states, ratings, purchases, cart items, reading progress, and the book
catalog are read once and mapped to those schemas.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timezone as dt_timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.db.models import Avg

from apps.accounts.enums import ReadingStatus
from apps.accounts.models import UserBook
from apps.cart.models import CartItem
from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.library.models import Entitlement
from apps.orders.models import Order, OrderItem
from apps.reading.models import ReadingProgress
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review


def ensure_repo_root_on_path() -> Path:
    """Make ``ai_features`` and ``recommendation_system`` importable."""
    base_dir = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve().parents[4]))
    repo_root = base_dir.resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    return repo_root


ensure_repo_root_on_path()

from ai_features.schemas.book import Book as BookSchema  # noqa: E402
from ai_features.schemas.enums import InteractionType  # noqa: E402
from ai_features.schemas.interaction import Interaction  # noqa: E402
from ai_features.schemas.user import User as UserSchema  # noqa: E402
from ai_features.schemas.user_book_state import UserBookState  # noqa: E402


# Preference keys accepted by the API. The storefront writes camelCase; older
# exports / API callers may use the Pydantic snake_case names.
TOPIC_KEYS = (
    "preferredTopics",
    "preferred_topics",
    "favoriteTopics",
    "favorite_topics",
    "favoriteGenres",
    "favorite_genres",
)
AUTHOR_KEYS = ("favoriteAuthors", "favorite_authors")
GOAL_KEYS = ("goals", "readingGoals", "reading_goals")


@dataclass
class ReaderData:
    """Everything the recommendation and preview features need for one user."""

    user_schema: UserSchema
    states: Dict[str, UserBookState]
    interactions: List[Interaction]
    books: Dict[str, BookSchema]
    book_models: Dict[str, Book]
    preferences: Dict[str, Any]

    def catalog_books(self) -> List[BookSchema]:
        """Only published books are recommendable candidates."""
        return [
            self.books[book_id]
            for book_id, model in self.book_models.items()
            if model.status == BookStatus.PUBLISHED
        ]

    def interacted_books(self) -> Dict[str, BookSchema]:
        return {
            interaction.book_id: self.books[interaction.book_id]
            for interaction in self.interactions
            if interaction.book_id in self.books
        }


def parse_preferences(user) -> Dict[str, Any]:
    """Return the user's JSON preferences object (never raises)."""
    raw = getattr(user, "preferences", "") or ""
    if isinstance(raw, dict):
        return dict(raw)
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _try_parse_list(value: str) -> Optional[List[Any]]:
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError):
        parsed = None
    if isinstance(parsed, list):
        return parsed
    try:
        parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return None
    if isinstance(parsed, (list, tuple)):
        return list(parsed)
    return None


def _string_list(value: Any) -> List[str]:
    """Normalize DB metadata values that may be arrays or stringified arrays."""
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        parsed = _try_parse_list(text)
        items = parsed if parsed is not None else [text]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]
    cleaned: List[str] = []
    for item in items:
        if item is None:
            continue
        if isinstance(item, dict):
            # Some chapter exports use {"title": ...} entries.
            item = item.get("title") or item.get("name") or ""
        text_item = " ".join(str(item).replace("\xa0", " ").split())
        if text_item:
            cleaned.append(text_item)
    return cleaned


def _coerce_preference_list(value: Any) -> List[str]:
    """Normalize a preference list from JSON arrays or plain form text."""
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        parsed = _try_parse_list(text)
        if parsed is not None:
            items = parsed
        else:
            items = text.replace("\r", "\n").replace(";", "\n").replace(",", "\n").split("\n")
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]
    cleaned: List[str] = []
    seen = set()
    for item in items:
        if item is None:
            continue
        text_item = " ".join(str(item).replace("\xa0", " ").split())
        key = text_item.casefold()
        if text_item and key not in seen:
            seen.add(key)
            cleaned.append(text_item)
    return cleaned


def _preference_value(preferences: Dict[str, Any], keys) -> Any:
    for key in keys:
        if key in preferences and preferences[key] not in (None, ""):
            return preferences[key]
    return None


def build_user_schema(
    user, preferences: Optional[Dict[str, Any]] = None
) -> UserSchema:
    preferences = parse_preferences(user) if preferences is None else preferences
    return UserSchema(
        user_uuid=str(user.pk),
        preferred_topics=_coerce_preference_list(
            _preference_value(preferences, TOPIC_KEYS)
        ),
        favorite_authors=_coerce_preference_list(
            _preference_value(preferences, AUTHOR_KEYS)
        ),
        goals=_coerce_preference_list(_preference_value(preferences, GOAL_KEYS)),
        # Goals embeddings are not stored in Django; metadata/behavior signals
        # still work, and the preview prompt can use the goal text directly.
        goals_embeddings=None,
    )


def _as_datetime(value: Any, fallback: Optional[datetime] = None) -> datetime:
    """Return a timezone-aware datetime for the Interaction schema."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime.combine(value, time.min, tzinfo=dt_timezone.utc)
    elif value:
        text_value = str(value).strip()
        if text_value.endswith("+00"):
            text_value += ":00"
        dt = datetime.fromisoformat(text_value)
    else:
        dt = fallback or dt_timezone.utcnow().replace(tzinfo=dt_timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_timezone.utc)
    return dt


def _clamp_rating(value: Any) -> float:
    try:
        rating = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(rating):
        return 0.0
    return min(max(rating, 0.0), 5.0)


def _load_books() -> tuple[Dict[str, BookSchema], Dict[str, Book]]:
    review_averages = {
        str(row["book_id"]): float(row["avg_rating"])
        for row in Review.objects.filter(status=ReviewStatus.PUBLISHED)
        .values("book_id")
        .annotate(avg_rating=Avg("rating"))
        if row["avg_rating"] is not None
    }
    schemas: Dict[str, BookSchema] = {}
    models: Dict[str, Book] = {}
    books = (
        Book.objects.prefetch_related("author", "category")
        .order_by("id")
    )
    for book in books:
        book_id = str(book.pk)
        meta = book.meta_data if isinstance(book.meta_data, dict) else {}
        categories = [category.name for category in book.category.all() if category.name]
        topics = _string_list(meta.get("topics")) or list(categories)
        related_subjects = _string_list(meta.get("related_subjects")) or list(
            categories
        )
        chapters = _string_list(
            meta.get("chapters_level2")
            or meta.get("chapters_level_2")
            or meta.get("chaptersLevel2")
            or meta.get("chapters")
        )
        authors = [author.name for author in book.author.all() if author.name]
        rating = review_averages.get(book_id)
        if rating is None:
            rating = meta.get("source_average_rating")
        schemas[book_id] = BookSchema(
            book_id=book_id,
            title=book.title,
            topics=topics,
            related_subjects=related_subjects,
            chapters_level_2=chapters,
            authors=authors,
            description=book.description or "",
            average_rating=_clamp_rating(rating),
            is_available=book.status == BookStatus.PUBLISHED,
            embedding_representation=None,
        )
        models[book_id] = book
    return schemas, models


def _add_interaction(
    interactions: List[Interaction],
    *,
    user_uuid: str,
    book_id: str,
    interaction_type: InteractionType,
    timestamp: Any,
    rating_value: Optional[int] = None,
    known_books: Dict[str, BookSchema],
) -> None:
    if book_id not in known_books:
        return
    try:
        interactions.append(
            Interaction(
                user_uuid=user_uuid,
                book_id=book_id,
                interaction_type=interaction_type,
                timestamp=_as_datetime(timestamp),
                rating_value=rating_value,
            )
        )
    except ValueError:
        # A malformed legacy row should never fail the whole request.
        return


def load_reader_data(user) -> ReaderData:
    """Build recommendation/preview inputs for one Django user."""
    preferences = parse_preferences(user)
    user_schema = build_user_schema(user, preferences)
    books, book_models = _load_books()
    user_uuid = user_schema.user_uuid

    flags: Dict[str, Dict[str, Any]] = {}
    interactions: List[Interaction] = []
    rating_events: Dict[str, tuple[datetime, int]] = {}
    purchase_books = set()

    def state_for(book_id: str) -> Dict[str, Any]:
        return flags.setdefault(book_id, {})

    def record_rating(book_id: str, rating: Any, timestamp: Any) -> None:
        try:
            value = int(rating)
        except (TypeError, ValueError):
            return
        if not 1 <= value <= 5:
            return
        ts = _as_datetime(timestamp)
        existing = rating_events.get(book_id)
        if existing is None or ts > existing[0]:
            rating_events[book_id] = (ts, value)

    # --- Shelf entries: want-to-read, currently reading, read, ratings ---
    for entry in UserBook.objects.filter(user=user):
        book_id = str(entry.book_id)
        if book_id not in books:
            continue
        state = state_for(book_id)
        timestamp = entry.updated_at or entry.created_at
        if entry.status == ReadingStatus.WANT_TO_READ:
            state["wishlist_added"] = True
            _add_interaction(
                interactions,
                user_uuid=user_uuid,
                book_id=book_id,
                interaction_type=InteractionType.WISHLIST_ADDED,
                timestamp=timestamp,
                known_books=books,
            )
        elif entry.status == ReadingStatus.CURRENTLY_READING:
            state["currently_reading"] = True
        elif entry.status == ReadingStatus.READ:
            state["completed"] = True
            completed_at = (
                _as_datetime(entry.finished_date, fallback=_as_datetime(timestamp))
                if entry.finished_date
                else timestamp
            )
            _add_interaction(
                interactions,
                user_uuid=user_uuid,
                book_id=book_id,
                interaction_type=InteractionType.COMPLETED,
                timestamp=completed_at,
                known_books=books,
            )
        if entry.rating:
            record_rating(book_id, entry.rating, timestamp)

    # --- Reviews (the storefront stores star ratings here) ---
    for review in Review.objects.filter(user=user):
        book_id = str(review.book_id)
        if book_id not in books:
            continue
        state_for(book_id)
        record_rating(
            book_id, review.rating, review.updated_at or review.created_at
        )

    # --- Purchases: non-cancelled orders and active entitlements ---
    order_items = (
        OrderItem.objects.filter(order__user=user)
        .exclude(order__status=Order.Status.CANCELLED)
        .select_related("order")
    )
    for item in order_items:
        if item.book_id is None:
            continue
        book_id = str(item.book_id)
        if book_id not in books:
            continue
        state_for(book_id)["purchased"] = True
        purchase_books.add(book_id)
        _add_interaction(
            interactions,
            user_uuid=user_uuid,
            book_id=book_id,
            interaction_type=InteractionType.PURCHASE,
            timestamp=item.order.created_at,
            known_books=books,
        )

    for entitlement in Entitlement.objects.filter(
        user=user, status=Entitlement.Status.ACTIVE
    ):
        book_id = str(entitlement.book_id)
        if book_id not in books:
            continue
        state_for(book_id)["purchased"] = True
        if book_id not in purchase_books:
            purchase_books.add(book_id)
            _add_interaction(
                interactions,
                user_uuid=user_uuid,
                book_id=book_id,
                interaction_type=InteractionType.PURCHASE,
                timestamp=entitlement.granted_at
                or entitlement.created_at,
                known_books=books,
            )

    # --- Server cart ---
    for book_id in CartItem.objects.filter(
        cart__user=user, book__isnull=False
    ).values_list("book_id", flat=True):
        book_id = str(book_id)
        if book_id in books:
            state_for(book_id)["in_cart"] = True

    # --- Reader progress: currently reading + long-reading-session signal ---
    progress_by_book: Dict[str, tuple[datetime, int]] = {}
    for progress in ReadingProgress.objects.filter(user=user):
        book_id = str(progress.book_id)
        if book_id not in books:
            continue
        state = state_for(book_id)
        bps = int(progress.progress_bps or 0)
        if 0 < bps < 10000 and not state.get("completed"):
            state["currently_reading"] = True
        ts = _as_datetime(progress.last_read_at)
        existing = progress_by_book.get(book_id)
        if existing is None or ts > existing[0]:
            progress_by_book[book_id] = (ts, max(bps, existing[1] if existing else 0))
    for book_id, (ts, bps) in progress_by_book.items():
        if bps >= 2500:
            _add_interaction(
                interactions,
                user_uuid=user_uuid,
                book_id=book_id,
                interaction_type=InteractionType.LONG_READING_SESSION,
                timestamp=ts,
                known_books=books,
            )

    # Latest rating becomes both a state (exclusion) and one RATING event.
    for book_id, (timestamp, rating) in rating_events.items():
        state_for(book_id)["rating"] = rating
        _add_interaction(
            interactions,
            user_uuid=user_uuid,
            book_id=book_id,
            interaction_type=InteractionType.RATING,
            timestamp=timestamp,
            rating_value=rating,
            known_books=books,
        )

    states: Dict[str, UserBookState] = {}
    for book_id, state in flags.items():
        if book_id not in books:
            continue
        rating = state.get("rating")
        states[book_id] = UserBookState(
            user_uuid=user_uuid,
            book_id=book_id,
            in_cart=bool(state.get("in_cart")),
            purchased=bool(state.get("purchased")),
            currently_reading=bool(state.get("currently_reading")),
            completed=bool(state.get("completed")),
            wishlist_added=bool(state.get("wishlist_added")),
            rating=rating if isinstance(rating, int) and 1 <= rating <= 5 else None,
        )

    interactions.sort(
        key=lambda item: (
            item.timestamp,
            item.book_id,
            item.interaction_type.value,
            item.rating_value or 0,
        )
    )
    return ReaderData(
        user_schema=user_schema,
        states=states,
        interactions=interactions,
        books=books,
        book_models=book_models,
        preferences=preferences,
    )


def data_fingerprint(reader: ReaderData) -> str:
    """Stable cache version so cached lists refresh after data changes."""
    payload = {
        "books": [
            reader.books[book_id].model_dump()
            for book_id in sorted(reader.books)
        ],
        "user": reader.user_schema.model_dump(),
        "states": [
            reader.states[book_id].model_dump()
            for book_id in sorted(reader.states)
        ],
        "interactions": [
            interaction.model_dump(mode="json")
            for interaction in reader.interactions
        ],
    }
    encoded = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:20]


def preference_language(preferences: Dict[str, Any]) -> str:
    """Preferred preview language, defaulting to English."""
    value = (preferences or {}).get("language") or "English"
    return str(value).strip() or "English"
