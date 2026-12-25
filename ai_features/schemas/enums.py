# This file centralizes every fixed set of named values used across the
# recommendation system. Keeping them here means every other
# module refers to the same names instead of scattering raw strings
# around the codebase.

from enum import Enum
from typing import Literal


class InteractionType(str, Enum):
    """
    Represents user actions that can affect recommendation signals.

    These interactions are not all equally important. Their
    importance/weight will be handled later by the behavioral
    scoring configuration rather than hard-coded here.
    """

    WISHLIST_ADDED = "wishlist_added"
    #WISHLIST_REMOVED = "wishlist_removed"
    RATING = "rating"
    PURCHASE = "purchase"
    COMPLETED = "completed"
    LONG_READING_SESSION = "long_reading_session"


class RecommendationReasonType(str, Enum):
    """
    Identifies the type of explanation behind a recommendation.

    The actual human-readable explanation will be generated later
    by the explanations/reasons.py module.
    """

    METADATA_MATCH = "metadata_match"  # topics and related subjects
    AUTHOR_MATCH = "author_match"
    BEHAVIOR_MATCH = "behavior_match"
    GOALS_MATCH = "goals_match"
    TOP_RATED = "top_rated"


class SignalType(str, Enum):
    """
    Identifies the recommendation signals used by the scoring system.

    Keeping these names centralized allows the scoring and ranking
    layers to refer to signals consistently.
    """

    BEHAVIORAL = "behavioral"
    PREFERENCE = "preference"
    TOP_RATED = "top_rated"


PreferredLanguage = Literal["en", "ar"]