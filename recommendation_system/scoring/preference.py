# # This file computes the Preference signal: how well a candidate book
# # matches what the user explicitly SAID they like (not what they
# # did — that's behavioral.py). It has four independent
# # sub-components, each compared differently:
# #   - preferred_topics  -> metadata similarity vs candidate.topics
# #   - favorite_authors  -> metadata similarity vs candidate.authors
# #   - goals             -> semantic similarity vs the candidate.embedding_representation
# #
# # If all preference sub-components are unavailable (including the case
# # where a user skipped preferences onboarding entirely), this
# # function returns None — a missing Preference signal — which,
# # combined with a missing Behavioral signal (a brand new user with no
# # history either), is what actually triggers cold-start handling (displaying top-rated books).


# from typing import Dict, Optional, Tuple
# from pydantic import BaseModel, ConfigDict

# from config.recommendation_config import RecommendationConfig
# from ai_features.schemas.book import Book
# from ai_features.schemas.user import User
# from scoring.normalization import redistribute_weights
# from scoring.similarity_methods.metadata_similarity import metadata_similarity
# from scoring.similarity_methods.semantic_similarity import semantic_similarity

# # Relative weights for the four sub-components. 
# # They affect how much each compnent contributes to 
# # the preference score of the candidate book.
# # These don't need to sum to 1 — redistribute_weights
# # handles that regardless of what they start at (see scoring/normalization.py).
# _RELATIVE_WEIGHTS = {
#     "topics": 0.8,
#     "related_subjects": 0.8,
#     "authors": 0.6,
#     "goals": 0.6,
# }

# class PreferenceBreakdown(BaseModel):
#     # Weighted contribution of each preference signal.
#     contributions: Dict[str, float]

#     # The user goal that best matched the candidate book.
#     matched_goal: Optional[str] = None

#     model_config = ConfigDict(frozen=True)

#     @property
#     def score(self) -> float:
#         # The total preference score is the sum of its weighted contributions.
#         return sum(self.contributions.values())

# def _compute_goals_score(
#     candidate_book: Book, user: User, config: RecommendationConfig
# ) -> Optional[Tuple[float, str]]:
#     """
#     Compare the candidate against EACH of the user's goal embeddings
#     individually (not one merged embedding for all goals — see
#     schemas/user.py's goals_embeddings field) and return the single
#     best-matching goal's (similarity, goal_text) pair. This is what
#     lets why_recommended.py say WHICH goal a book matches, not just
#     "matches your goals" generically.

#     Returns None if goals/goals_embeddings aren't usable (not stated,
#     mismatched lengths, or every per-goal semantic_similarity call
#     returns None — always true in Phase 1, see semantic_similarity.py).
#     """
#     if not user.goals or not user.goals_embeddings:
#         return None
#     if len(user.goals) != len(user.goals_embeddings):
#         return None  # defensive: malformed data, treat as unavailable

#     best_similarity = None
#     best_goal_text = None
#     for goal_text, goal_embedding in zip(user.goals, user.goals_embeddings):
#         similarity = semantic_similarity(goal_embedding, candidate_book.embedding_representation)
#         if similarity is None:
#             continue
#         if best_similarity is None or similarity > best_similarity:
#             best_similarity = similarity
#             best_goal_text = goal_text

#     if best_similarity is None:
#         return None
#     return best_similarity, best_goal_text


# def get_matched_goal(
#     candidate_book: Book, user: User, config: RecommendationConfig
# ) -> Optional[str]:
#     """
#     Return the text of the single best-matching goal for this
#     candidate, or None if no goal match is available. Used by
#     why_recommended.py for GOALS_MATCH evidence — a second call to
#     _compute_goals_score, duplicating a small amount of computation
#     rather than threading the result through, consistent with how
#     this system already handles similar small, low-cost duplication
#     elsewhere (e.g. scoring/behavioral.py's get_behavioral_evidence).
#     """
#     result = _compute_goals_score(candidate_book, user, config)
#     return result[1] if result is not None else None


# def _compute_sub_scores_and_weights(
#     candidate_book: Book, user: User, config: RecommendationConfig
# ) -> Optional[Tuple[Dict[str, float], Dict[str, float], Optional[str]]]:
#     """
#     Shared by calculate_preference_breakdown, calculate_preference_score,
#     and get_preference_contributions so all of them compute the
#     preference sub-components the same way.

#     Returns (sub_scores, normalized_weights, matched_goal):

#     - sub_scores: raw score for each available sub-component
#       (topics / related_subjects / authors / goals).
#     - normalized_weights: those sub-components' weights, scaled to
#       sum to 1 (see scoring/normalization.py).
#     - matched_goal: the text of the best-matching goal, or None if
#       goals are unavailable.

#     Returns None if none of the preference sub-components are available.
#     """
#     sub_scores: Dict[str, float] = {}

#     if user.preferred_topics and candidate_book.topics:
#         sub_scores["topics"] = metadata_similarity(user.preferred_topics, candidate_book.topics)
        
#     if user.preferred_topics and candidate_book.related_subjects:
#             sub_scores["related_subjects"] = metadata_similarity(user.preferred_topics, candidate_book.related_subjects)    

#     if user.favorite_authors and candidate_book.authors:
#         sub_scores["authors"] = metadata_similarity(
#             user.favorite_authors, candidate_book.authors
#         )

#     goals_result = _compute_goals_score(candidate_book, user, config)
    
#     matched_goal = None
    
#     if goals_result is not None:
#         sub_scores["goals"] = goals_result[0]   
#         matched_goal = goals_result[1]

#     normalized_weights = redistribute_weights(_RELATIVE_WEIGHTS, sub_scores.keys())
#     if normalized_weights is None:
#         return None

#     return sub_scores, normalized_weights, matched_goal

# def calculate_preference_breakdown(
#     candidate_book: Book, user: User, config: RecommendationConfig
# ) -> Optional[PreferenceBreakdown]:
#     # Calculate preference signals and their normalized weights once.
#     result = _compute_sub_scores_and_weights(candidate_book, user, config)

#     if result is None:
#         return None

#     sub_scores, normalized_weights, matched_goal = result

#     # Store the weighted contribution of each preference signal.
#     contributions = {
#         key: normalized_weights[key] * sub_scores[key]
#         for key in normalized_weights
#     }

#     return PreferenceBreakdown(
#         contributions=contributions,
#         matched_goal=matched_goal,
#     )

# def calculate_preference_score(
#     candidate_book: Book, user: User, config: RecommendationConfig
# ) -> Optional[float]:
#     """
#     Compute the Preference signal score for one candidate book.

#     Returns None if none of the preference sub-components are computable
#     for this user right now (missing signal, spec section 11) — the
#     caller (scoring/final_score.py) is responsible for redistributing
#     the Preference weight to the other signals when this happens.
#     """
#     result = _compute_sub_scores_and_weights(candidate_book, user, config)
#     if result is None:
#         return None

#     sub_scores, normalized_weights, _ = result
#     return sum(normalized_weights[key] * sub_scores[key] for key in normalized_weights)


# def get_preference_contributions(
#     candidate_book: Book, user: User, config: RecommendationConfig
# ) -> Dict[str, float]:
#     """
#     Return each available sub-component's actual contribution to the
#     final Preference score (normalized_weight * sub_score) — used
#     ONLY by why_recommended.py to decide which sub-component(s), if
#     any, are worth mentioning as a reason. Keys present depend on
#     what's available for this user right now: e.g. a user with no
#     favorite_authors stated will never have an "authors" key here.

#     Returns an empty dict if the Preference signal is unavailable
#     entirely (same condition under which calculate_preference_score
#     returns None).
#     """
#     result = _compute_sub_scores_and_weights(candidate_book, user, config)
#     if result is None:
#         return {}

#     sub_scores, normalized_weights, _ = result
#     return {key: normalized_weights[key] * sub_scores[key] for key in normalized_weights}





# This file computes the Preference signal: how well a candidate book
# matches what the user explicitly SAID they like (not what they
# did — that's behavioral.py). It has four independent
# sub-components, each compared differently:
#   - preferred_topics  -> metadata similarity vs candidate.topics
#   - related_subjects  -> metadata similarity vs candidate.related_subjects
#   - favorite_authors  -> metadata similarity vs candidate.authors
#   - goals             -> semantic similarity vs the candidate embedding
#
# If all preference sub-components are unavailable (including the case
# where a user skipped preferences onboarding entirely), this
# function returns None — a missing Preference signal — which, combined
# with a missing Behavioral signal, is what triggers cold-start handling.
#
# The `signals` argument carries retrieval scores computed once per
# user (see ai_features/retrieval/candidate_pool.py). When it is given,
# semantic sub-scores are LOOKED UP instead of recomputed pairwise; a
# book that was never retrieved scores 0.0, which the zero-drop below
# then removes so it does not dilute the remaining sub-components.

from typing import TYPE_CHECKING, Dict, Optional, Tuple

from pydantic import BaseModel, ConfigDict

from config.recommendation_config import RecommendationConfig
from ai_features.schemas.book import Book
from ai_features.schemas.user import User
from scoring.normalization import redistribute_weights
from scoring.similarity_methods.metadata_similarity import metadata_similarity
from scoring.similarity_methods.semantic_similarity import semantic_similarity

if TYPE_CHECKING:
    from retrieval.candidate_pool import CandidateSignals


def _relative_weights(config: RecommendationConfig) -> Dict[str, float]:
    """Configured weights for the four sub-components."""
    return {
        "topics": config.preference.topics,
        "related_subjects": config.preference.related_subjects,
        "authors": config.preference.authors,
        "goals": config.preference.goals,
    }


class PreferenceBreakdown(BaseModel):
    # Weighted contribution of each preference signal.
    contributions: Dict[str, float]

    # The user goal that best matched the candidate book.
    matched_goal: Optional[str] = None

    model_config = ConfigDict(frozen=True)

    @property
    def score(self) -> float:
        # The total preference score is the sum of its weighted contributions.
        return sum(self.contributions.values())


def _compute_goals_score(
    candidate_book: Book,
    user: User,
    config: RecommendationConfig,
    signals: Optional["CandidateSignals"] = None,
) -> Optional[Tuple[float, str]]:
    """
    Compare the candidate against EACH of the user's goal embeddings
    individually and return the single best-matching goal's
    (similarity, goal_text) pair, so why_recommended.py can say WHICH
    goal a book matches.

    Returns None if goals/goals_embeddings aren't usable (not stated, or
    mismatched lengths).
    """
    if not user.goals or not user.goals_embeddings:
        return None
    if len(user.goals) != len(user.goals_embeddings):
        return None  # defensive: malformed data, treat as unavailable

    best_similarity = None
    best_goal_text = None

    for index, (goal_text, goal_embedding) in enumerate(
        zip(user.goals, user.goals_embeddings)
    ):
        if signals is not None:
            # Retrieval already answered this query; 0.0 = not retrieved.
            similarity = signals.semantic_for_goal(index, candidate_book.book_id)
        else:
            similarity = semantic_similarity(
                goal_embedding, candidate_book.embedding_representation
            )

        if similarity is None:
            continue
        if best_similarity is None or similarity > best_similarity:
            best_similarity = similarity
            best_goal_text = goal_text

    if best_similarity is None:
        return None
    return best_similarity, best_goal_text


def get_matched_goal(
    candidate_book: Book,
    user: User,
    config: RecommendationConfig,
    signals: Optional["CandidateSignals"] = None,
) -> Optional[str]:
    """
    Return the text of the single best-matching goal for this candidate,
    or None if no goal match is available. Used by why_recommended.py
    for GOALS_MATCH evidence.
    """
    result = _compute_goals_score(candidate_book, user, config, signals)
    return result[1] if result is not None else None


def _compute_sub_scores_and_weights(
    candidate_book: Book,
    user: User,
    config: RecommendationConfig,
    signals: Optional["CandidateSignals"] = None,
) -> Optional[Tuple[Dict[str, float], Dict[str, float], Optional[str]]]:
    """
    Shared by every public function below so all of them compute the
    preference sub-components the same way.

    Returns (sub_scores, normalized_weights, matched_goal), or None if
    no sub-component is available at all.
    """
    sub_scores: Dict[str, float] = {}

    if user.preferred_topics and candidate_book.topics:
        sub_scores["topics"] = metadata_similarity(
            user.preferred_topics, candidate_book.topics
        )

    if user.preferred_topics and candidate_book.related_subjects:
        sub_scores["related_subjects"] = metadata_similarity(
            user.preferred_topics, candidate_book.related_subjects
        )

    if user.favorite_authors and candidate_book.authors:
        sub_scores["authors"] = metadata_similarity(
            user.favorite_authors, candidate_book.authors
        )

    goals_result = _compute_goals_score(candidate_book, user, config, signals)

    matched_goal = None

    if goals_result is not None:
        sub_scores["goals"] = goals_result[0]
        matched_goal = goals_result[1]

    # A sub-component that matched nothing should not dilute the ones
    # that did match: with retrieval, "not retrieved" arrives as 0.0 and
    # would otherwise keep a third of the weight. Only drop zeros when
    # something non-zero survived, so an all-zero preference still
    # yields a score of 0.0 rather than a missing signal.
    if sub_scores and any(score > 0 for score in sub_scores.values()):
        sub_scores = {
            key: score for key, score in sub_scores.items() if score > 0
        }

    normalized_weights = redistribute_weights(
        _relative_weights(config), sub_scores.keys()
    )
    if normalized_weights is None:
        return None

    return sub_scores, normalized_weights, matched_goal


def calculate_preference_breakdown(
    candidate_book: Book,
    user: User,
    config: RecommendationConfig,
    signals: Optional["CandidateSignals"] = None,
) -> Optional[PreferenceBreakdown]:
    # Calculate preference signals and their normalized weights once.
    result = _compute_sub_scores_and_weights(candidate_book, user, config, signals)

    if result is None:
        return None

    sub_scores, normalized_weights, matched_goal = result

    # Store the weighted contribution of each preference signal.
    contributions = {
        key: normalized_weights[key] * sub_scores[key]
        for key in normalized_weights
    }

    return PreferenceBreakdown(
        contributions=contributions,
        matched_goal=matched_goal,
    )


def calculate_preference_score(
    candidate_book: Book,
    user: User,
    config: RecommendationConfig,
    signals: Optional["CandidateSignals"] = None,
) -> Optional[float]:
    """
    Compute the Preference signal score for one candidate book.

    Returns None if none of the preference sub-components are computable
    for this user right now (missing signal, spec section 11) — the
    caller (scoring/final_score.py) is responsible for redistributing
    the Preference weight to the other signals when this happens.
    """
    result = _compute_sub_scores_and_weights(candidate_book, user, config, signals)
    if result is None:
        return None

    sub_scores, normalized_weights, _ = result
    return sum(normalized_weights[key] * sub_scores[key] for key in normalized_weights)


def get_preference_contributions(
    candidate_book: Book,
    user: User,
    config: RecommendationConfig,
    signals: Optional["CandidateSignals"] = None,
) -> Dict[str, float]:
    """
    Return each available sub-component's actual contribution to the
    final Preference score (normalized_weight * sub_score) — used ONLY
    by why_recommended.py to decide which sub-component(s) are worth
    mentioning as a reason.

    Returns an empty dict if the Preference signal is unavailable
    entirely.
    """
    result = _compute_sub_scores_and_weights(candidate_book, user, config, signals)
    if result is None:
        return {}

    sub_scores, normalized_weights, _ = result
    return {key: normalized_weights[key] * sub_scores[key] for key in normalized_weights}