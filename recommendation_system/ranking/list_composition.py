# This file composes the scored part of the final list from two
# sources: the personalized picks (top matches, chosen with MMR over
# all scored eligible books) and exploration — deliberately including
# some LOW-final_score eligible books, not just the top matches, to
# avoid a "filter bubble" and give books the other
# signals rarely surface a chance to be seen. It reuses
# scoring/final_score.py's own scores — no separate clustering,
# embedding-distance search, or category logic (see the design
# discussion: K-means and similar were considered and rejected as
# unnecessary complexity when the existing score ranking already
# answers "how close is this to the user's known taste" directly —
# low score IS the definition of "far from known taste" here).
#
# Exploration books get NO Why Recommended (why_recommended.py is
# never called for them) — showing "why" would misrepresent a
# deliberately-distant pick as a confident personalized match.
#
# This is NOT the same mechanism as ranking/fallback.py. Exploration
# assumes personalized scoring worked fine and there are PLENTY of
# eligible books to choose from — it's an optional quality-of-experience
# choice. Fallback handles the case where personalized scoring
# couldn't produce enough results at all. They solve different
# problems and are not interchangeable (see design discussion).

from typing import List, Tuple

from config.recommendation_config import RecommendationConfig
from ranking.mmr import apply_mmr
from ai_features.schemas.book import Book
from ai_features.schemas.recommendation import RankedBook


def split_personalized_and_exploration(
    ranked_eligible_books: List[Tuple[Book, float]],
    limit: int,
    user_state: str,
    config: RecommendationConfig,
) -> List[RankedBook]:
    """
    `ranked_eligible_books` must already be sorted by final_score
    descending, covering every eligible book that has a score (not
    just the usual top-K) — scoring/final_score.py's output for the
    whole eligible set, not a pre-trimmed list.

    Returns up to `limit` RankedBook entries: the top portion tagged
    "personalized", and a smaller portion pulled from the LOWEST
    scores among the remaining eligible books tagged "exploration".
    The two portions never overlap (exploration is drawn only from
    eligible books NOT already selected as personalized).
    """
    exploration_ratio = (
        config.mature_exploration_ratio
        if user_state == "mature"
        else config.cold_exploration_ratio
    )
    exploration_count = round(limit * exploration_ratio)
    personalized_count = limit - exploration_count

    # The personalized portion goes through MMR over ALL scored
    # eligible books, not just the top few — the MMR trade-off is
    # controlled by config.mmr.lambda_ (a high lambda keeps relevance
    # dominant so low-score books rarely win a slot). If results
    # start drifting away from the user's taste, raise lambda first,
    # and only then consider limiting MMR to a smaller top pool.
    personalized_slice = apply_mmr(ranked_eligible_books, personalized_count, config)

    # Exploration draws from what MMR did NOT select, so the two
    # portions never overlap. `remaining` keeps the original
    # descending-score order, so its tail holds the lowest scores.
    selected_ids = {book.book_id for book, _ in personalized_slice}
    remaining = [pair for pair in ranked_eligible_books if pair[0].book_id not in selected_ids]
    exploration_slice = remaining[-exploration_count:] if exploration_count > 0 else []

    ranked_books = [
        RankedBook(book=book, score=score, source="personalized")
        for book, score in personalized_slice
    ] + [
        RankedBook(book=book, score=score, source="exploration")
        for book, score in exploration_slice
    ]

    return ranked_books