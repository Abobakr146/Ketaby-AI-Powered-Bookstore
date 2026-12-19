# This file centralizes every configurable value the recommendation
# engine uses, rather than scattered across the codebase.

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from ai_features.schemas.enums import InteractionType


class SignalWeights(BaseModel):

    preference: float
    behavioral: float
    top_rated: float

    model_config = ConfigDict(frozen=True)


class BehavioralEventWeights(BaseModel):

    add_to_wishlist: float = 0.8
    purchased: float = 1.0
    completed: float = 0.7
    long_reading_session: float = 0.5

    model_config = ConfigDict(frozen=True)


class RatingWeights(BaseModel):

    one_star: float = -0.9
    two_stars: float = -0.8
    three_stars: float = 0.3
    four_stars: float = 0.8
    five_stars: float = 0.9

    model_config = ConfigDict(frozen=True)
    
    def for_rating(self, rating: int) -> float:
        """
        Return the weight for a given rating (1-5).
        """
        if rating == 1:
            return self.one_star
        elif rating == 2:
            return self.two_stars
        elif rating == 3:
            return self.three_stars
        elif rating == 4:
            return self.four_stars
        elif rating == 5:
            return self.five_stars
        else:
            raise ValueError(f"Invalid rating: {rating}")


# # calculating the overall rating for books
# class BayesianRatingConfig(BaseModel):
#     """
#     Parameters for the Bayesian-adjusted rating score used by the
#     Top-rated signal, preventing a book with very
#     few ratings from outranking one with many. A book below
#     `min_ratings_threshold` yields no rating signal at all (None —
#     a missing signal), not a punitive 0.0.
#     """

#     global_avg_rating: float
#     confidence_constant: int
#     min_ratings_threshold: int = 10

#     model_config = {"frozen": True}


class MMRConfig(BaseModel):
    """
    Maximum Marginal Relevance settings for diversity re-ranking.
    `lambda_` trades off relevance vs diversity
    (1.0 = relevance only, 0.0 = diversity only).
    """

    # 0.5 is the conventional MMR default (equal relevance/diversity weighting). increasing lambda prioritizes relevance to the user's preferences, potentially reducing recommendation diversity.
    lambda_: float = 0.7  # was 0.5

    max_same_author_in_results: Optional[int] = 2

    model_config = {"frozen": True}


class CacheConfig(BaseModel):

    ttl_hours: int = 24
    invalidation_events: List[InteractionType] = Field(
        default_factory=lambda: [
            InteractionType.COMPLETED,
            InteractionType.RATING,
            InteractionType.WISHLIST_ADDED,
        ]
    )

    model_config = {"frozen": True}


class ExplanationConfig(BaseModel):
    """
    "Why Recommended" reason selection
    """

    min_contribution_threshold: float = 0.05
    max_reasons: int = 5

    model_config = {"frozen": True}
    
    
################ new
class PreferenceConfig(BaseModel):
    """
    Relative weights of the Preference sub-components. They do not
    need to sum to 1 — redistribute_weights() normalizes whatever
    sub-components are actually available for a given user/book.
    """

    topics: float = 0.8
    related_subjects: float = 0.8
    authors: float = 0.6
    goals: float = 0.6

    model_config = {"frozen": True}


class RetrievalConfig(BaseModel):
    """
    Semantic retrieval settings. The retriever answers two questions,
    both with a top-k query: "which books are nearest to a book this
    user interacted with" and "which books are nearest to a stated
    goal". A book outside the top-k has no detected similarity (0.0);
    no pair is ever compared directly.

    Which books get scored is not configured here — the engine scores
    every eligible book.
    """

    # Neighbours fetched per seed book, and per goal embedding, after
    # restricting the search to the user's eligible books.
    per_query_k: int = 30

    model_config = {"frozen": True}
##################        


class RecommendationConfig(BaseModel):
    """
    The single, centralized configuration object for the
    recommendation engine. One instance of this is
    associated with one `algorithm_version` — changing any
    behavior-affecting value here means a new config_version,
    a released config is never edited in place).
    """

    algorithm_version: str = "v1.0"

    # these weights determine how much each signal contributes to the final score for a candidate book; ther are not the scores themselves, which are computed per-book.
    cold_user_weights: SignalWeights = Field(
        default_factory=lambda: SignalWeights(
            preference=0.6, behavioral=0.35, top_rated=0.05
        )
    )
    mature_user_weights: SignalWeights = Field(
        default_factory=lambda: SignalWeights(
            preference=0.45, behavioral=0.5, top_rated=0.05
        )
    )

    # minimum number of interactions
    cold_mature_threshold: int = 5
    cold_exploration_ratio: float = 0.1
    mature_exploration_ratio: float = 0.2

    behavioral_event_weights: BehavioralEventWeights = Field(
        default_factory=BehavioralEventWeights
    )
    
    behavioral_metadata_semantic_alpha: float = 0.4
    
    rating_weights: RatingWeights = Field(default_factory=RatingWeights)
    # bayesian_rating: BayesianRatingConfig = Field(default_factory=lambda: BayesianRatingConfig(global_avg_rating=4.0, confidence_constant=20))
    mmr: MMRConfig = Field(default_factory=MMRConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    explanation: ExplanationConfig = Field(default_factory=ExplanationConfig)
    
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)  # new
    preference: PreferenceConfig = Field(default_factory=PreferenceConfig)  # new

    default_recommendation_limit: int = 10 # can be overridden per-request (from the frontend), but this is the default if not specified
    max_recommendation_limit: int = 50

    # minimum eligible personalized results before
    # falling back to top-rated.
    min_personalized_books: int = 5

    model_config = {"frozen": True}