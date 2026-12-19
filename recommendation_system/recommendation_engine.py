# # This file is the engine: it runs the whole pipeline for ONE user and
# # returns a RecommendationResult. It contains no scoring or ranking
# # logic of its own — every step below is a call into a module that was
# # built and decided separately; the engine only fixes the ORDER:
# #
# #   1. user state          (scoring/user_state.py)     cold or mature
# #   2. eligibility         (eligibility.py)            spec section 7
# #   3. score breakdown for (scoring/final_score.py)    every eligible book,
# #      every eligible book                             not just a top-K
# #   4. compose the list    (ranking/fallback.py, which calls
# #                           ranking/list_composition.py and ranking/mmr.py)
# #                           personalized + exploration, then fallback,
# #                           then random, until `limit` is reached
# #   5. Why Recommended     (why_recommended.py)        personalized books ONLY
# #
# # It is a PURE function on purpose (Phase 1): everything it needs
# # arrives as arguments (user, interactions, books, per-book states),
# # and nothing is read from or written to a database, a cache, or an
# # API. That's what lets the same function run on hand-made fixtures
# # now, on the synthetic dataset for offline evaluation (spec section
# # 23), and later behind Django, where a thin layer will load data from
# # the database into these same schemas and call this function
# # unchanged. Caching, authentication, and the API contract belong to
# # that Django layer, not here.
# #
# # Bayesian rating parameters: `config` must already carry up-to-date
# # bayesian_rating values (see scoring/top_rated.py's
# # compute_bayesian_rating_config). That function scans the whole
# # catalog, so it should run once per cache refresh in the caller —
# # NOT inside this function, which runs once per user.

# import random
# from typing import Dict, List, Optional

# from config.recommendation_config import RecommendationConfig
# from eligibility import filter_eligible_books
# from ranking.fallback import generate_ranked_recommendations
# from ranking.ranking import rank_and_limit
# from ai_features.schemas.book import Book
# from ai_features.schemas.interaction import Interaction
# from ai_features.schemas.recommendation import RecommendationItem, RecommendationResult
# from ai_features.schemas.user import User
# from ai_features.schemas.user_book_state import UserBookState
# from scoring.final_score import calculate_score_breakdown
# from scoring.user_state import determine_user_state
# from recommendation_system.why_recommended.reasons import get_recommendation_reasons


# def generate_recommendations(
#     user: User,
#     user_interactions: List[Interaction],
#     interacted_books: Dict[str, Book],
#     catalog_books: List[Book],
#     user_book_states: Dict[str, UserBookState],
#     config: RecommendationConfig,
#     limit: Optional[int] = None,
#     rng: Optional[random.Random] = None,
# ) -> RecommendationResult:
#     """
#     Build the recommendation list for one user.

#     `interacted_books` maps book_id -> Book for every book referenced
#     in `user_interactions` (same contract as
#     scoring/behavioral.py). `user_book_states` maps book_id ->
#     UserBookState for books the user has some recorded state with;
#     a missing entry means "no exclusion applies" (see eligibility.py).
#     `limit` defaults to config.default_recommendation_limit and is
#     capped at config.max_recommendation_limit. `rng` is only used by
#     the last-resort random tier — pass a seeded random.Random for a
#     reproducible run (spec section 23).
#     """
#     requested_limit = limit if limit is not None else config.default_recommendation_limit
#     if requested_limit <= 0:
#         raise ValueError(f"limit must be positive, got {requested_limit}")
#     effective_limit = min(requested_limit, config.max_recommendation_limit)

#     user_state = determine_user_state(user_interactions, config)
#     eligible_books = filter_eligible_books(catalog_books, user_book_states)

#     # Score EVERY eligible book (not only a top-K): exploration needs
#     # the low end of the ranking, and the personalized MMR pass needs
#     # the whole pool to choose from. A book only counts as a
#     # personalized candidate if Preference or Behavioral actually gave
#     # it a score above 0 — Top-rated alone gives every well-rated book
#     # a score, but that isn't personalization. Every other eligible
#     # book stays in `eligible_books`, so the fallback and random tiers
#     # can still reach it.
#     scored_books = []
#     breakdowns = {}
#     for book in eligible_books:
#         breakdown = calculate_score_breakdown(
#             book, user, user_interactions, interacted_books, config, user_state
#         )
#         if breakdown is not None and breakdown.has_personal_signal:
#             scored_books.append((book, breakdown.final_score))
#             breakdowns[book.book_id] = breakdown

#     # rank_and_limit used purely as a deterministic sort (score
#     # descending, ties by book_id) — the limit equals the list length
#     # so nothing is cut here; trimming to `limit` happens during
#     # list composition.
#     scored_books = rank_and_limit(scored_books, len(scored_books))

#     ranked_books = generate_ranked_recommendations(
#         scored_books, eligible_books, effective_limit, user_state, config, rng
#     )

#     items = []
#     for position, ranked in enumerate(ranked_books, start=1):
#         # Only personalized books get structured reasons — exploration,
#         # fallback, and random picks aren't confident personalized
#         # matches, so explaining them as such would mislead the user.
#         reasons = (
#             get_recommendation_reasons(
#                 ranked.book,
#                 user,
#                 user_interactions,
#                 interacted_books,
#                 config,
#                 breakdowns[ranked.book.book_id],
#             )
#             if ranked.source == "personalized"
#             else []
#         )
#         items.append(
#             RecommendationItem(
#                 book_id=ranked.book.book_id,
#                 rank=position,
#                 score=ranked.score,
#                 source=ranked.source,
#                 reasons=reasons,
#                 algorithm_version=config.algorithm_version,
#             )
#         )

#     return RecommendationResult(
#         items=items,
#         user_state=user_state,
#         algorithm_version=config.algorithm_version,
#     )








#new
# This file is the engine: it runs the whole pipeline for ONE user and
# returns a RecommendationResult. It contains no scoring or ranking
# logic of its own — every step below is a call into a module that was
# built and decided separately; the engine only fixes the ORDER:
#
#   1. user state          (scoring/user_state.py)     cold or mature
#   2. eligibility         (eligibility.py)            spec section 7
#   3. retrieval           (ai_features/retrieval/)    candidate signals
#   4. score breakdown     (scoring/final_score.py)    per candidate
#   5. compose the list    (ranking/fallback.py, which calls
#                           ranking/list_composition.py and ranking/mmr.py)
#   6. Why Recommended     (why_recommended.py)        personalized ONLY
#
# `retriever=None` keeps the old all-pairs numpy behaviour, which is
# what run_from_db.py's --verify mode compares against pgvector.

import random
from typing import Dict, List, Optional

from config.recommendation_config import RecommendationConfig
from eligibility import filter_eligible_books
from ranking.fallback import generate_ranked_recommendations
from ranking.ranking import rank_and_limit
from recommendation_system.retrieval.candidate_pool import build_candidate_signals
from recommendation_system.retrieval.retriever import CandidateRetriever
from ai_features.schemas.book import Book
from ai_features.schemas.interaction import Interaction
from ai_features.schemas.recommendation import RecommendationItem, RecommendationResult
from ai_features.schemas.user import User
from ai_features.schemas.user_book_state import UserBookState
from scoring.final_score import calculate_score_breakdown
from scoring.user_state import determine_user_state
from recommendation_system.why_recommended.reasons import get_recommendation_reasons


def generate_recommendations(
    user: User,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    catalog_books: List[Book],
    user_book_states: Dict[str, UserBookState],
    config: RecommendationConfig,
    limit: Optional[int] = None,
    rng: Optional[random.Random] = None,
    retriever: Optional[CandidateRetriever] = None,
) -> RecommendationResult:
    """
    Build the recommendation list for one user.

    `interacted_books` maps book_id -> Book for every book referenced
    in `user_interactions` (same contract as scoring/behavioral.py).
    `user_book_states` maps book_id -> UserBookState for books the user
    has some recorded state with; a missing entry means "no exclusion
    applies" (see eligibility.py).

    `limit` defaults to config.default_recommendation_limit, is capped
    at config.max_recommendation_limit, and is then capped again by the
    number of eligible books — asking for 20 out of 6 available is not
    an error, it just returns 6.

    `rng` is only used by the last-resort random tier — pass a seeded
    random.Random for a reproducible run.

    `retriever` supplies semantic scores from top-k retrieval. Without
    it every semantic comparison is computed pairwise in numpy, which is the baseline --verify compares against.
    """
    requested_limit = limit if limit is not None else config.default_recommendation_limit
    if requested_limit <= 0:
        raise ValueError(f"limit must be positive, got {requested_limit}")

    user_state = determine_user_state(user_interactions, config)
    eligible_books = filter_eligible_books(catalog_books, user_book_states)

    effective_limit = min(
        requested_limit,
        config.max_recommendation_limit,
        len(eligible_books),
    )

    if effective_limit <= 0:
        return RecommendationResult(
            items=[],
            user_state=user_state,
            algorithm_version=config.algorithm_version,
        )

    # Candidate signals. Without a retriever every semantic comparison
    # falls back to the pairwise numpy baseline.
    signals = None
    if retriever is not None:
        signals = build_candidate_signals(
            user=user,
            interacted_book_ids=[item.book_id for item in user_interactions],
            candidate_book_ids=[book.book_id for book in eligible_books],
            retriever=retriever,
            config=config,
        )

    # Every eligible book is scored. Retrieval contributes a semantic
    # score where it has one, but it never decides WHICH books are
    # considered: MMR's diversity is metadata-only and the exploration
    # tier needs the low-score tail, so both need the full eligible set.
    scored_books = []
    breakdowns = {}
    for book in eligible_books:
        breakdown = calculate_score_breakdown(
            book,
            user,
            user_interactions,
            interacted_books,
            config,
            user_state,
            signals,
        )
        if breakdown is not None and breakdown.has_personal_signal:
            scored_books.append((book, breakdown.final_score))
            breakdowns[book.book_id] = breakdown

    # rank_and_limit used purely as a deterministic sort (score
    # descending, ties by book_id) — the limit equals the list length
    # so nothing is cut here.
    scored_books = rank_and_limit(scored_books, len(scored_books))

    ranked_books = generate_ranked_recommendations(
        scored_books, eligible_books, effective_limit, user_state, config, rng
    )

    items = []
    for position, ranked in enumerate(ranked_books, start=1):
        # Only personalized books get structured reasons — exploration,
        # fallback, and random picks are not confident personalized
        # matches, so explaining them as such would mislead the user.
        reasons = (
            get_recommendation_reasons(
                ranked.book,
                user,
                user_interactions,
                interacted_books,
                config,
                breakdowns[ranked.book.book_id],
            )
            if ranked.source == "personalized"
            else []
        )
        items.append(
            RecommendationItem(
                book_id=ranked.book.book_id,
                rank=position,
                score=ranked.score,
                source=ranked.source,
                reasons=reasons,
                algorithm_version=config.algorithm_version,
            )
        )

    return RecommendationResult(
        items=items,
        user_state=user_state,
        algorithm_version=config.algorithm_version,
    )