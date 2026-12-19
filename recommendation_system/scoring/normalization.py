# This file has ONE job, used at two different levels of the scoring
# pipeline: given a set of relative weights and which of them are
# currently available, return weights that are properly normalized
# (missing ones removed, the rest scaled so they sum to 1)
#
# It's used both:
#   - WITHIN a signal, to combine its own sub-components (e.g.
#     scoring/preference.py combining preferred_topics / favorite_authors
#     / goals, whose configured weights don't sum to 1 on their own —
#     that's fine, this function fixes that regardless of what they
#     start at).
#   - ACROSS the top-level signals (Behavioral / Preference / Freshness
#     / Top-rated) in scoring/final_score.py, when a whole signal is
#     unavailable for a user (e.g. Behavioral is None for a cold user).
#
# Both cases are the exact same math, so there's one function instead
# of duplicating this logic in every file that needs it.

from typing import Dict, Iterable, Optional


def redistribute_weights(
    relative_weights: Dict[str, float], available_keys: Iterable[str]
) -> Optional[Dict[str, float]]:
    """
    Keep only the weights whose key is in `available_keys`, then scale
    them so they sum to exactly 1. The input weights do NOT need to
    sum to 1 themselves — scaling by their own total handles that
    regardless of what they start at (e.g. {0.8, 0.6, 0.6} and
    {0.4, 0.3, 0.3} both end up fully normalized the same way, just
    with different relative influence between the three).

    Returns None if none of the weights are available (every key was
    missing) — the caller should treat this as "the whole thing is a
    missing signal" (e.g. Preference returns None if topics, authors,
    AND goals are all unavailable), not as all-zero weights.
    """
    available = set(available_keys)
    active_weights = {
        key: weight for key, weight in relative_weights.items() if key in available
    }

    total = sum(active_weights.values())
    if total == 0:
        return None

    return {key: weight / total for key, weight in active_weights.items()}