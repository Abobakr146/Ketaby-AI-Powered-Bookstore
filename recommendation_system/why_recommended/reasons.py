# This file builds the structured reasons behind a recommendation
# the recommendation system determines WHAT the
# reasons are and WHY, in structured form; an LLM (not built here)
# only converts the result of get_recommendation_reasons() into
# natural-language wording later. This file never produces text
# meant to be shown directly to a user.
#
# Every reason's `contribution` is its real share of the book's final
# score, taken from the ScoreBreakdown that scoring/final_score.py
# already computed:
#   - Preference: the signal's contribution is split between topics /
#     authors / goals in proportion to each sub-component's value.
#   - Behavioral: the signal's contribution is split between the
#     interacted books behind it in proportion to each book's positive
#     contribution (books that pulled the score DOWN, e.g. low
#     ratings, are never reasons).
#   - Top-rated: no sub-components, so it's the whole signal's
#     contribution.
# Because all of these are on the same scale, they can be compared to
# ONE threshold (config.explanation.min_contribution_threshold) and
# ranked together regardless of which signal they came from. The
# top config.explanation.max_reasons are returned. A book can end up
# with zero, one, or several reasons of the same type; there is no
# "one reason per signal" rule.

from typing import Dict, List

from ..config.recommendation_config import RecommendationConfig
from ai_features.schemas.book import Book
from ai_features.schemas.enums import RecommendationReasonType
from ai_features.schemas.interaction import Interaction
from ai_features.schemas.recommendation import RecommendationReason
from ai_features.schemas.user import User
#from scoring.behavioral import get_behavioral_evidence
from ..scoring.final_score import ScoreBreakdown
#from scoring.preference import get_matched_goal, get_preference_contributions
from ..scoring.similarity_methods.metadata_similarity import get_matched_items
from ..scoring.top_rated import calculate_top_rated_score


def _preference_reasons(
    candidate_book: Book, user: User, config: RecommendationConfig, breakdown: ScoreBreakdown
) -> List[RecommendationReason]:
    signal_contribution = breakdown.contributions.get("preference")
    if signal_contribution is None or signal_contribution <= 0:
        return []

    # Reuse the prefernce calculations already stored in ScoreBreakdown
    preference_breakdown = breakdown.preference_breakdown
    
    if preference_breakdown is None:
        return[]

    sub_values = preference_breakdown.contributions
    sub_total = preference_breakdown.score
    if sub_total <= 0:
        return []

    threshold = config.explanation.min_contribution_threshold

    def share_of_signal(component: str) -> float:
        return signal_contribution * sub_values[component] / sub_total

    reasons: List[RecommendationReason] = []

    if "topics" in sub_values and share_of_signal("topics") >= threshold:
        reasons.append(
            RecommendationReason(
                reason_type=RecommendationReasonType.METADATA_MATCH,
                contribution=share_of_signal("topics"),
                matched_topics=get_matched_items(user.preferred_topics, candidate_book.topics),
            )
        )
        
    if "related_subjects" in sub_values and share_of_signal("related_subjects") >= threshold:
            reasons.append(
                RecommendationReason(
                    reason_type=RecommendationReasonType.METADATA_MATCH,
                    contribution=share_of_signal("related_subjects"),
                    matched_related_subjects=get_matched_items(user.preferred_topics, candidate_book.related_subjects),
                )
            )    

    if "authors" in sub_values and share_of_signal("authors") >= threshold:
        reasons.append(
            RecommendationReason(
                reason_type=RecommendationReasonType.AUTHOR_MATCH,
                contribution=share_of_signal("authors"),
                matched_authors=get_matched_items(
                    user.favorite_authors, candidate_book.authors
                ),
            )
        )

    if "goals" in sub_values and share_of_signal("goals") >= threshold:
        # Each goal has its own embedding (schemas/user.py), so the
        # single best-matching goal can be named specifically.
        matched_goal = preference_breakdown.matched_goal
        reasons.append(
            RecommendationReason(
                reason_type=RecommendationReasonType.GOALS_MATCH,
                contribution=share_of_signal("goals"),
                matched_goals=[matched_goal] if matched_goal is not None else [],
            )
        )

    return reasons


def _behavioral_reasons(
    candidate_book: Book,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    config: RecommendationConfig,
    breakdown: ScoreBreakdown,
) -> List[RecommendationReason]:
    signal_contribution = breakdown.contributions.get("behavioral")
    if signal_contribution is None or signal_contribution <= 0:
        return []

    positive_evidence = [
        evidence
        for evidence in breakdown.behavioral_evidence
        if evidence.contribution > 0
    ]
    positive_total = sum(evidence.contribution for evidence in positive_evidence)
    if positive_total <= 0:
        return []

    threshold = config.explanation.min_contribution_threshold
    reasons: List[RecommendationReason] = []
    for evidence in positive_evidence:
        share = signal_contribution * evidence.contribution / positive_total
        if share >= threshold:
            reasons.append(
                RecommendationReason(
                    reason_type=RecommendationReasonType.BEHAVIOR_MATCH,
                    contribution=share,
                    related_book_title=evidence.interacted_book.title,
                    related_interaction_types=evidence.interaction_types,
                )
            )
    return reasons


def _top_rated_reason(
    candidate_book: Book, config: RecommendationConfig, breakdown: ScoreBreakdown
) -> List[RecommendationReason]:
    contribution = breakdown.contributions.get("top_rated")
    if contribution is None or contribution < config.explanation.min_contribution_threshold:
        return []

    return [
        RecommendationReason(
            reason_type=RecommendationReasonType.TOP_RATED,
            contribution=contribution,
            rating_score=calculate_top_rated_score(candidate_book),
        )
    ]


def get_recommendation_reasons(
    candidate_book: Book,
    user: User,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    config: RecommendationConfig,
    breakdown: ScoreBreakdown,
) -> List[RecommendationReason]:
    """
    Build the final, ranked list of structured reasons for one
    candidate book — up to config.explanation.max_reasons, ranked by
    each reason's contribution across all signals combined.
    `breakdown` is the ScoreBreakdown computed for this same book by
    scoring/final_score.py (the engine already has it).
    """
    all_reasons = (
        _preference_reasons(candidate_book, user, config, breakdown)
        + _behavioral_reasons(candidate_book, user_interactions, interacted_books, config, breakdown)
        + _top_rated_reason(candidate_book, config, breakdown)
    )

    all_reasons.sort(key=lambda reason: reason.contribution, reverse=True)
    return all_reasons[: config.explanation.max_reasons]