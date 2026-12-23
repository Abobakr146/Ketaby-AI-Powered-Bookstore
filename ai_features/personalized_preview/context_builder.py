from collections import defaultdict
from typing import Dict, Iterable, List, Optional

from ai_features.schemas.book import Book
from ai_features.schemas.enums import InteractionType
from ai_features.schemas.interaction import Interaction
from ai_features.schemas.user import User
from ai_features.schemas.user_book_state import UserBookState

from ai_features.personalized_preview.schemas import (
    InteractionContext,
    PreviewContext,
    UserBookContext,
)


SELECTED_STATES = {
    "in_cart": "in_cart",
    "purchased": "purchased",
    "currently_reading": "currently_reading",
    "completed": "completed",
    "wishlist_added": "wishlist_added",
}


def build_reader_context(
    user: User,
    user_book_states: Iterable[UserBookState],
    interactions: Iterable[Interaction],
    books: Dict[str, Book],
    exclude_book_id: Optional[str] = None,
) -> PreviewContext:
    """
    Build the reader context from all selected states and interactions.

    State-derived signals take precedence over equivalent interaction
    records. Only high ratings and long reading sessions are taken
    from the interaction history.
    """

    books_context = defaultdict(
        lambda: {
            "state_signals": [],
            "interactions": [],
        }
    )

    # 1. Collect selected UserBookState signals.
    for state in user_book_states:
        if state.user_uuid != user.user_uuid:
            continue
        if state.book_id == exclude_book_id:     
            continue

        selected_signals = [
            signal_name
            for field_name, signal_name in SELECTED_STATES.items()
            if getattr(state, field_name)
        ]

        if selected_signals:
            books_context[state.book_id]["state_signals"].extend(
                selected_signals
            )

    # 2. Collect only the selected interaction types.
    for interaction in interactions:
        if interaction.user_uuid != user.user_uuid:
            continue
        if interaction.book_id == exclude_book_id:  
            continue

        if interaction.interaction_type == InteractionType.RATING:
            if interaction.rating_value is None or interaction.rating_value < 4:
                continue

        elif interaction.interaction_type != InteractionType.LONG_READING_SESSION:
            continue

        book_id = interaction.book_id

        books_context[book_id]["interactions"].append(
            InteractionContext(
                interaction_type=interaction.interaction_type.value,
                rating_value=(
                    interaction.rating_value
                    if interaction.interaction_type == InteractionType.RATING
                    else None
                ),
            )
        )

    # 3. Enrich the selected signals with their book topics.
    selected_books = []

    for book_id, signals in books_context.items():
        book = books.get(book_id)

        # Ignore records whose related book is unavailable.
        if book is None:
            continue

        selected_books.append(
            UserBookContext(
                book_topics=list(book.topics),
                book_related_subjects=list(book.related_subjects),
                book_chapters_level2=list(book.chapters_level_2),
                state_signals=signals["state_signals"],
                interactions=[
                    InteractionContext(
                        interaction_type=item.interaction_type,
                        book_topics=list(book.topics),
                        book_related_subjects=list(book.related_subjects),
                        book_chapters_level2=list(book.chapters_level_2),
                        rating_value=item.rating_value,
                    )
                    for item in signals["interactions"]
                ],
            )
        )

    # 4. Return the complete reader context.
    return PreviewContext(
        preferred_topics=list(user.preferred_topics),
        favorite_authors=list(user.favorite_authors),
        goals=list(user.goals),
        books=selected_books,
    )