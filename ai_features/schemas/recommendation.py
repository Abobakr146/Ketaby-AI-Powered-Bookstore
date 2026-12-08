# This file holds recommendation-result schemas: RecommendationReason
# (one structured "why" behind a recommendation), RankedBook (a book
# in the final list tagged with which tier it came from), and the
# engine's output, RecommendationItem / RecommendationResult.
# RecommendationRequest is deliberately NOT built here — it's the API
# contract (spec section 18), a Django-phase concern.
#
# RecommendationReason is the structured, pre-LLM representation of
# "why was this book recommended" (spec section 22) — the
# recommendation system determines this; an LLM (built separately,
# later) only turns it into natural-language wording. It must never
# be skipped or invented by the LLM directly.
#
# All evidence fields on RecommendationReason are optional and
# reason_type-specific — only the fields relevant to a given
# reason_type are populated, the rest stay at their empty/None
# default. A dedicated subclass per reason_type would be "cleaner" in
# a type-checking sense, but is more complexity than this project's
# scale justifies.

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ai_features.schemas.book import Book
from ai_features.schemas.enums import InteractionType, RecommendationReasonType

# Which tier of the final list a book came from (see ranking/fallback.py
# and ranking/list_composition.py). Only "personalized" books get
# structured reasons (Why Recommended).
RecommendationSource = Literal["personalized", "exploration", "fallback", "random"]


class RecommendationReason(BaseModel):
    """
    One structured reason behind a recommendation. `contribution` is
    how much THIS piece of evidence contributed to the book's final
    score, on the final-score scale (scoring/final_score.py's
    ScoreBreakdown): a Preference sub-component (topics / authors /
    goals) or one interacted book behind the Behavioral signal gets
    its share of that signal's contribution, and TOP_RATED (no
    sub-components) gets the whole Top-rated contribution. Because
    every reason uses the same scale, reasons from different signals
    can be ranked together and compared to one threshold
    (config.explanation.min_contribution_threshold), which is what
    why_recommended.py does. The evidence fields below exist only to
    support wording.
    """

    reason_type: RecommendationReasonType
    contribution: float

    matched_topics: List[str] = []
    matched_related_subjects: List[str] = []
    matched_authors: List[str] = []

    # GOALS_DESCRIPTION_MATCH evidence
    matched_goals: List[str] = []

    # BEHAVIOR_MATCH evidence (one specific interacted book, chosen as
    # the strongest evidence — see scoring/behavioral.py's
    # get_behavioral_evidence, sorted by contribution)
    related_book_title: Optional[str] = None
    related_interaction_types: List[InteractionType] = []

    # TOP_RATED evidence
    rating_score: Optional[float] = None

    model_config = ConfigDict(frozen=True)


class RankedBook(BaseModel):
    """
    One book in a final recommendation list, tagged with WHERE it
    came from: "personalized" (top final_score matches), "exploration"
    (deliberately low-final_score matches shown for diversity),
    "fallback" (ranked by Top-rated, filling a shortfall), or
    "random" (diverse random eligible books, the last-resort tier).
    This tag decides who gets Why Recommended — only "personalized".

    `score` is None for "random" books: no meaningful score exists
    for them, and 0.0 would read as a real, bad score.
    """

    book: Book
    score: Optional[float]
    source: RecommendationSource

    model_config = ConfigDict(frozen=True)


class RecommendationItem(BaseModel):
    """
    One entry in the engine's output (spec section 18's response
    shape: book_id, rank, score, structured reasons, algorithm_version,
    plus `source`). `score` is an internal ranking value, not a
    probability or rating (spec section 20), and is None for "random"
    items. `reasons` is empty for every source except "personalized"
    — a frontend shows the Why Recommended action only when it is
    non-empty.
    """

    book_id: str
    rank: int
    score: Optional[float]
    source: RecommendationSource
    reasons: List[RecommendationReason] = []
    algorithm_version: str

    model_config = ConfigDict(frozen=True)


class RecommendationResult(BaseModel):
    """
    The engine's complete output for one request. `user_state`
    replaces the old cold_start/fallback result states: the weights
    already handle cold vs mature inside scoring, and each item's
    `source` already says where it came from, so a list-level state
    would only repeat that. An empty result (no eligible books at
    all) is `is_empty`; a generation failure is a Django-layer
    concern, not something the engine reports.
    """

    items: List[RecommendationItem]
    user_state: Literal["cold", "mature"]
    algorithm_version: str

    model_config = ConfigDict(frozen=True)

    @property
    def is_empty(self) -> bool:
        return len(self.items) == 0