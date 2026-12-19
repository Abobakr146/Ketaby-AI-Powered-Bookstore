# This file ties every other scoring module together into one final
# per-book score. It does exactly two things:
#   1. Picks a base weight profile (cold_user_weights or
#      mature_user_weights) based on the user's state — this is the
#      INTENDED priority between signals (spec section 9).
#   2. Computes each signal, drops any that came back None (missing),
#      and redistributes the remaining weights via the same
#      redistribute_weights() used everywhere else in this system —
#      this is what ACTUALLY happens given what data is available
#      for this specific user/book (spec section 11).
#
# These are deliberately two separate steps, not one — the weight
# profile encodes "what SHOULD matter most for a user like this", and
# redistribution handles "what CAN we actually use right now".
#
# The result is a ScoreBreakdown, not just a number, because two other
# parts of the system need more than the total:
#   - `contributions`: each signal's real share of the final score
#     (effective weight x signal score). They sum to final_score, so
#     they're all on ONE scale — which is what why_recommended.py needs
#     to rank reasons from different signals against each other fairly.
#   - `has_personal_signal`: True only if Preference or Behavioral
#     produced a score above 0. Top-rated alone gives EVERY well-rated
#     book a score, but that isn't personalization, so the engine only
#     treats a book as a personalized candidate when this is True;
#     everything else belongs to the fallback pool.
#
# `config` here is assumed to already have an up-to-date
# `bayesian_rating` (i.e. the caller already ran
# scoring/top_rated.py's compute_bayesian_rating_config() once for
# this recommendation cycle — see that function's docstring for why
# it must NOT be recomputed per candidate book).
#
# Returns None if every signal is unavailable for this user/book
# pair — the caller decides what to do about it (ranking/fallback.py).

from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from config.recommendation_config import RecommendationConfig
from ai_features.schemas.book import Book
from ai_features.schemas.interaction import Interaction
from ai_features.schemas.user import User
# from scoring.behavioral import calculate_behavioral_score
from scoring.behavioral import BehavioralEvidence, get_behavioral_evidence, calculate_behavioral_score_from_evidence
from scoring.normalization import redistribute_weights
#from scoring.preference import calculate_preference_score
from scoring.preference import PreferenceBreakdown, calculate_preference_breakdown
from scoring.top_rated import calculate_top_rated_score
# from scoring.user_state import determine_user_state


class ScoreBreakdown(BaseModel):
    """
    The final score plus where it came from. `contributions` maps a
    signal name ("preference", "behavioral", "top_rated") to
    effective_weight * signal_score, only for signals that were
    available; the values sum to `final_score`.
    """

    final_score: float
    contributions: Dict[str, float]
    has_personal_signal: bool
    preference_breakdown: Optional[PreferenceBreakdown] = None
    # keep evidence so explanations cn reuse the scoring callations
    behavioral_evidence: List[BehavioralEvidence] = Field(default_factory=list)

    model_config = ConfigDict(frozen=True)


# def calculate_score_breakdown(
#     candidate_book: Book,
#     user: User,
#     user_interactions: List[Interaction],
#     interacted_books: Dict[str, Book],
#     config: RecommendationConfig,
#     user_state: str,
# ) -> Optional[ScoreBreakdown]:
#     """
#     Compute the final score for one candidate book, combining
#     Preference, Behavioral, and Top-rated, along with each signal's
#     contribution. `interacted_books` maps book_id -> Book for every
#     book referenced in `user_interactions` (same contract as
#     scoring/behavioral.py's calculate_behavioral_score).

#     Returns None if no signal was computable at all.
#     """
#     #user_state = determine_user_state(user_interactions, config)
#     base_weights = (
#         config.mature_user_weights if user_state == "mature" else config.cold_user_weights
#     )

#     scores: Dict[str, float] = {}

#     preference_breakdown = calculate_preference_breakdown(candidate_book, user, config)
#     if preference_breakdown is not None:
#         scores["preference"] = preference_breakdown.score

#     behavioral_evidence = get_behavioral_evidence(candidate_book, user_interactions, interacted_books, config)

#     behavioral_score = calculate_behavioral_score_from_evidence(behavioral_evidence)
#     if behavioral_score is not None:
#         scores["behavioral"] = behavioral_score

#     top_rated_score = calculate_top_rated_score(candidate_book)
#     if top_rated_score is not None:
#         scores["top_rated"] = top_rated_score

#     relative_weights = {
#         "preference": base_weights.preference,
#         "behavioral": base_weights.behavioral,
#         "top_rated": base_weights.top_rated,
#     }
#     normalized_weights = redistribute_weights(relative_weights, scores.keys())

#     if normalized_weights is None:
#         return None

#     contributions = {key: normalized_weights[key] * scores[key] for key in normalized_weights}
#     has_personal_signal = (
#         scores.get("preference", 0.0) > 0 or scores.get("behavioral", 0.0) > 0
#     )

#     return ScoreBreakdown(
#         final_score=sum(contributions.values()),
#         contributions=contributions,
#         has_personal_signal=has_personal_signal,
#         behavioral_evidence=behavioral_evidence,
#         preference_breakdown=preference_breakdown,
#     )


######new
def calculate_score_breakdown(
    candidate_book: Book,
    user: User,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    config: RecommendationConfig,
    user_state: str,
    signals=None,
) -> Optional[ScoreBreakdown]:
    """
    Compute the final score for one candidate book, combining
    Preference, Behavioral, and Top-rated, along with each signal's
    contribution.

    `signals` carries retrieval scores computed once per user; when it
    is None every semantic comparison falls back to the numpy path.

    Returns None if no signal was computable at all.
    """
    base_weights = (
        config.mature_user_weights if user_state == "mature" else config.cold_user_weights
    )

    scores: Dict[str, float] = {}

    preference_breakdown = calculate_preference_breakdown(
        candidate_book, user, config, signals
    )
    if preference_breakdown is not None:
        scores["preference"] = preference_breakdown.score

    behavioral_evidence = get_behavioral_evidence(
        candidate_book, user_interactions, interacted_books, config, signals
    )

    behavioral_score = calculate_behavioral_score_from_evidence(behavioral_evidence)
    if behavioral_score is not None:
        scores["behavioral"] = behavioral_score

    top_rated_score = calculate_top_rated_score(candidate_book)
    if top_rated_score is not None:
        scores["top_rated"] = top_rated_score

    relative_weights = {
        "preference": base_weights.preference,
        "behavioral": base_weights.behavioral,
        "top_rated": base_weights.top_rated,
    }
    normalized_weights = redistribute_weights(relative_weights, scores.keys())

    if normalized_weights is None:
        return None

    contributions = {
        key: normalized_weights[key] * scores[key]
        for key in normalized_weights
    }
    has_personal_signal = (
        scores.get("preference", 0.0) > 0 or scores.get("behavioral", 0.0) > 0
    )

    return ScoreBreakdown(
        final_score=sum(contributions.values()),
        contributions=contributions,
        has_personal_signal=has_personal_signal,
        behavioral_evidence=behavioral_evidence,
        preference_breakdown=preference_breakdown,
    )
#############


# def calculate_final_score(
#     candidate_book: Book,
#     user: User,
#     user_interactions: List[Interaction],
#     interacted_books: Dict[str, Book],
#     config: RecommendationConfig,
#     user_state: str,
# ) -> Optional[float]:
#     """
#     Just the final score from calculate_score_breakdown, for callers
#     that don't need the per-signal detail. Returns a score in [0, 1],
#     or None if no signal was computable at all.
#     """
#     breakdown = calculate_score_breakdown(
#         candidate_book, user, user_interactions, interacted_books, config, user_state
#     )
#     return breakdown.final_score if breakdown is not None else None


#######new
def calculate_final_score(
    candidate_book: Book,
    user: User,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    config: RecommendationConfig,
    user_state: str,
    signals=None,
) -> Optional[float]:
    """
    Just the final score from calculate_score_breakdown, for callers
    that don't need the per-signal detail. Returns a score in [0, 1],
    or None if no signal was computable at all.
    """
    breakdown = calculate_score_breakdown(
        candidate_book,
        user,
        user_interactions,
        interacted_books,
        config,
        user_state,
        signals,
    )
    return breakdown.final_score if breakdown is not None else None
##########