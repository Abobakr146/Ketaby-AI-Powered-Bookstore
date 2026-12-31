# This file decides whether a user is "cold" or "mature",
# which determines which weight profile
# (config.cold_user_weights vs config.mature_user_weights) is used
# for that user's final score.
#
# "Positive interaction" here is NOT a separate, independently
# defined list — it deliberately reuses the exact same weight
# definitions scoring/behavioral.py already uses
# (config.behavioral_event_weights and config.rating_weights). An
# interaction counts as positive if its configured weight is greater
# than 0. This keeps "positive" meaning one consistent thing across
# the whole system, rather than this file inventing its own separate
# definition that could drift out of sync with behavioral.py's.
#
# The count that matters is DISTINCT BOOKS with at least one positive
# interaction, not the number of interaction records — a user who
# rated the same book 5 stars three times (e.g. re-rating) has shown
# evidence about ONE book, not three.

from typing import List, Literal

from ..config.recommendation_config import RecommendationConfig
from ai_features.schemas.enums import InteractionType
from ai_features.schemas.interaction import Interaction

UserState = Literal["cold", "mature"]

# Interaction types with a flat, fixed weight (same set used in
# scoring/behavioral.py). RATING is handled separately below because
# its weight depends on the star value.
_FLAT_WEIGHT_EVENTS = {
    InteractionType.WISHLIST_ADDED,
    InteractionType.PURCHASE,
    InteractionType.COMPLETED,
    InteractionType.LONG_READING_SESSION,
}


def _is_positive_interaction(interaction: Interaction, config: RecommendationConfig) -> bool:
    """
    True if this single interaction's configured weight is greater
    than 0, using the same weight tables scoring/behavioral.py uses.
    """
    if interaction.interaction_type == InteractionType.RATING:
        weight = config.rating_weights.for_rating(interaction.rating_value)
    elif interaction.interaction_type in _FLAT_WEIGHT_EVENTS:
        weights = config.behavioral_event_weights
        weight = {
            InteractionType.WISHLIST_ADDED: weights.add_to_wishlist,
            InteractionType.PURCHASE: weights.purchased,
            InteractionType.COMPLETED: weights.completed,
            InteractionType.LONG_READING_SESSION: weights.long_reading_session,
        }[interaction.interaction_type]
    else:
        weight = 0.0  # any type with no defined weight

    return weight > 0


def determine_user_state(
    user_interactions: List[Interaction], config: RecommendationConfig
) -> UserState:
    """
    Classify a user as "cold" or "mature" based on how many DISTINCT
    books they have at least one positive interaction with, compared
    against config.cold_mature_threshold.
    """
    positive_book_ids = {
        interaction.book_id
        for interaction in user_interactions
        if _is_positive_interaction(interaction, config)
    }

    if len(positive_book_ids) >= config.cold_mature_threshold:
        return "mature"
    return "cold"