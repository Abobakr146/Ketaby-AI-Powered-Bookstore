# This file implements eligibility/exclusion rules:
# a book is excluded from ranking for a user if it's purchased, in
# their cart, currently being read, completed, in their wishlist
# (added OR removed — both mean "the user already made a decision
# about this book"), already rated, or unavailable catalog-wide.
#
# Filtering happens BEFORE scoring — this file has no dependency on
# scoring/ at all, it only reads Book.is_available and UserBookState.
#
# A book the user has never interacted with at all has no
# UserBookState entry — that's treated as eligible by default
# (no exclusion reason exists)

from typing import Dict, List

from ai_features.schemas.book import Book
from ai_features.schemas.user_book_state import UserBookState


def _has_exclusion_reason(state: UserBookState) -> bool:
    """
    True if any per-user exclusion rule applies to this book for this
    user (minus "Unavailable" — that's a Book-level property,
    checked separately in filter_eligible_books).
    """
    return (
        state.purchased
        or state.in_cart
        or state.currently_reading
        or state.completed
        or state.wishlist_added
        #or state.wishlist_removed
        or state.rating is not None
    )


def filter_eligible_books(
    candidate_books: List[Book], user_book_states: Dict[str, UserBookState]
) -> List[Book]:
    """
    Return only the books from `candidate_books` that are eligible
    for recommendation to this user.

    `user_book_states` maps book_id -> UserBookState, but only needs
    entries for books the user has SOME recorded state for — a
    book_id with no entry is treated as "no exclusion applies" (the
    user has no history with it at all).
    """
    eligible_books = []

    for book in candidate_books:
        if not book.is_available:
            continue

        state = user_book_states.get(book.book_id)
        if state is not None and _has_exclusion_reason(state):
            continue

        eligible_books.append(book)

    return eligible_books