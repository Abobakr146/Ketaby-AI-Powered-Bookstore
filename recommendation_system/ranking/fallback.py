# This file decides how the final list gets filled, in three tiers
#
#   1. Personalized + exploration _ when there's enough personalized
#      signal (books with a real final_score). Composition between
#      personalized and exploration is ranking/list_composition.py's
#      job.
#   2. Fallback — if the list is still short of `limit`, fill the
#      remaining slots with Top-rated books, diversified with MMR.
#   3. Random — if it's STILL short (e.g. few books have enough
#      ratings to have a Top-rated score), fill the rest with random
#      eligible books, diversified with MMR using a constant
#      relevance so the picks spread out instead of clustering.
#
# An empty result therefore only happens when there are no eligible
# books at all. A book never appears in more than one tier.
#
# "Enough personalized signal" = the number of eligible books that got
# a real (non-None) final_score is at least
# config.min_personalized_books — NOT the output length, which tiers 2
# and 3 always push toward `limit` anyway. Below the threshold, the
# few scored books are kept as "personalized" but exploration is
# skipped, and the remaining
# slots go to tiers 2 and 3.
#
# Randomness: tier 3 shuffles its pool with an explicit random.Random
# so a caller can pass a seeded one for reproducible runs (spec
# section 23: record the seed whenever randomness is involved). With
# no rng passed, a fresh unseeded one is used.

import random
from typing import List, Optional, Set, Tuple

from config.recommendation_config import RecommendationConfig
from ranking.list_composition import split_personalized_and_exploration
from ranking.mmr import apply_mmr
from ai_features.schemas.book import Book
from ai_features.schemas.recommendation import RankedBook
from scoring.top_rated import calculate_top_rated_score


def _fill_with_fallback(
    used_ids: Set[str],
    eligible_books: List[Book],
    slots: int,
    config: RecommendationConfig,
) -> List[RankedBook]:
    """Tier 2: Top-rated books (diversified with MMR) not already used."""
    pool = [book for book in eligible_books if book.book_id not in used_ids]
    scored = [(book, calculate_top_rated_score(book)) for book in pool]
    # Books without enough ratings have no Top-rated score (None) —
    # they can't be ranked here, they're left for tier 3.
    scored = [(book, score) for book, score in scored if score is not None]

    #####new
    # BEFORE MMR: show candidates sorted by their top-rated score
    before_mmr = sorted(scored, key=lambda item: item[1], reverse=True)

    print("\n========== FALLBACK BEFORE MMR ==========")
    for book, score in before_mmr:
          print(f"Book ID: {book.book_id} | Score: {score}")
    #######

    diversified = apply_mmr(scored, slots, config)
    #return [RankedBook(book=book, score=score, source="fallback") for book, score in diversified] # old

    ####new
    print("\n========== FALLBACK AFTER MMR ==========")
    for book, score in diversified:
          print(f"Book ID: {book.book_id} | Score: {score}")

    return [
        RankedBook(book=book, score=score, source="fallback")
        for book, score in diversified
    ]
    #######

def _fill_with_random(
    used_ids: Set[str],
    eligible_books: List[Book],
    slots: int,
    config: RecommendationConfig,
    rng: random.Random,
) -> List[RankedBook]:
    """
    Tier 3: random eligible books not already used, spread out by MMR.
    The pool is sorted by book_id BEFORE shuffling so a seeded rng
    gives the same result regardless of the order books arrived in.
    Every book gets the same relevance (0.0), so MMR's only real
    signal is "be unlike what's already picked" — the first pick is
    effectively random (first in the shuffled pool), later picks
    favor books least similar to the ones already chosen.
    """
    pool = sorted(
        (book for book in eligible_books if book.book_id not in used_ids),
        key=lambda book: book.book_id,
    )
    rng.shuffle(pool)

    diversified = apply_mmr([(book, 0.0) for book in pool], slots, config)
    
    return [RankedBook(book=book, score=None, source="random") for book, _ in diversified]


def generate_ranked_recommendations(
    scored_eligible_books: List[Tuple[Book, float]],
    eligible_books: List[Book],
    limit: int,
    user_state: str,
    config: RecommendationConfig,
    rng: Optional[random.Random] = None,
) -> List[RankedBook]:
    """
    `scored_eligible_books` is every eligible book that got a real
    (non-None) final_score from scoring/final_score.py, sorted
    descending. `eligible_books` is the full eligible pool, the
    source for the fallback and random tiers.

    Returns up to `limit` RankedBook entries, in tier order:
    personalized + exploration, then fallback, then random.
    """
    rng = rng or random.Random()

    if len(scored_eligible_books) >= config.min_personalized_books:
        composed = split_personalized_and_exploration(
            scored_eligible_books, limit, user_state, config
        )
    else:
        composed = [
            RankedBook(book=book, score=score, source="personalized")
            for book, score in scored_eligible_books
        ][:limit]

    used_ids = {ranked.book.book_id for ranked in composed}
    slots = limit - len(composed)

    if slots > 0:
        fallback_ranked = _fill_with_fallback(used_ids, eligible_books, slots, config)
        composed = composed + fallback_ranked
        used_ids |= {ranked.book.book_id for ranked in fallback_ranked}
        slots = limit - len(composed)

    if slots > 0:
        composed = composed + _fill_with_random(used_ids, eligible_books, slots, config, rng)

    return composed