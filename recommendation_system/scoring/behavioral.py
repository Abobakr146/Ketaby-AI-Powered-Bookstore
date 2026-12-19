# It is item-based: the candidate is compared against
# EACH book the user interacted with, because averaging
# first would blur a user's distinct interests together (e.g. someone
# who likes both sci-fi and cookbooks would average into neither).
#
# Pipeline per interacted book:
#   1. Collect that book's distinct event types.
#   2. Sum the configured weight for each distinct event type present
#      (each event TYPE counts once, even if it happened more than
#      once — e.g. two separate "long reading session" events for the
#      same book still contribute that weight only once).
#   3. Compute that book's similarity to the candidate (metadata +
#      semantic, combined — see _combined_similarity below).
#
# Then across all interacted books: positive-weight books and
# negative-weight books are averaged SEPARATELY, and the negative average
# is subtracted from the positive average as a penalty, then clamped to [0, 1].
# This keeps a few bad ratings from being able to swing the score to an
# unreasonably low or negative value, while still letting them pull
# the score down (negative interactions reduce
# relevance, they don't hard-exclude).
#
# Returns None (a missing signal) if the user has no usable
# interaction history at all — this is what makes a
# user "cold" from the Behavioral signal's point of view, triggering
# weight redistribution in scoring/normalization.py rather than an
# unfairly low 0.0 score.
#
# behavioral score is calculated according to two types of similarity:
#   - metadata similarity: interacted_book.topics vs candidate.topics
#   - semantic similarity: interacted_book.embedding_representation vs candidate.embedding_representation
#
# Pipeline occuring between each interacted book and a candidate book (all interacted books and all other books):
# 1. Group interactions by book
#        |
#        v
# 2. event weight = sum of interactions of the interacted book
#        |
#        v
# 3. Calculate similarity between the interacted book and the candidate book
#        |
#        v
# 4. Calculate contribution per interacted book (event weight × similarity) (i.e. how much the interacted book contributes to the behavioral score of the current candidate book)
#        |
#        v
# 5. Separate positive and negative contributions
#        |
#        v
# 6. Calculate positive average and negative penalty
#        |
#        v
# 7. raw score = positive average - penalty
#        |
#        v
# 8. Clamp score to [0, 1]
#        |
#        v
# Output: Behavioral Score for this candidate book


# This file computes the Behavioral signal: how well a candidate book
# matches what the user has actually DONE (not what they said they
# like — that's preference.py). It is item-based: the candidate is
# compared against EACH book the user interacted with individually
# (not against one averaged "user profile vector"), because averaging
# first would blur a user's distinct interests together (e.g. someone
# who likes both sci-fi and cookbooks would average into neither).
#
# Pipeline per interacted book:
#   1. Collect that book's distinct event types.
#   2. Sum the configured weight for each distinct event type present
#      (each event TYPE counts once, even if it happened more than
#      once — e.g. two separate "long reading session" events for the
#      same book still contribute that weight only once).
#   3. Compute that book's similarity to the candidate (metadata +
#      semantic, combined via scoring/similarity_methods/book_similarity.py,
#      shared with ranking/mmr.py).
#   4. contribution = event_weight_sum * combined_similarity.
#
# Then across all interacted books: positive-weight books and
# negative-weight books (ratings of 1-2 stars are the only source of
# negative weight now that wishlist_removed is excluded) are averaged
# SEPARATELY, and the negative average is subtracted from the
# positive average as a penalty, then clamped to [0, 1]. This keeps a
# few bad ratings from being able to swing the score to an
# unreasonably low or negative value, while still letting them pull
# the score down (spec section 6: negative interactions reduce
# relevance, they don't hard-exclude).
#
# Returns None (a missing signal, per spec section 11) if the user
# has no usable interaction history at all — this is what makes a
# user "cold" from the Behavioral signal's point of view, triggering
# weight redistribution in scoring/normalization.py rather than an
# unfairly low 0.0 score.

from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from config.recommendation_config import RecommendationConfig
from ai_features.schemas.book import Book
from ai_features.schemas.enums import InteractionType
from ai_features.schemas.interaction import Interaction
from scoring.similarity_methods.book_similarity import book_similarity, get_book_similarity_components
from scoring.similarity_methods.book_similarity import _UNSET  # new

# Interaction types that contribute a flat, configured weight
# (everything except RATING, which is looked up by star value, and
# WISHLIST_REMOVED, which is excluded from Behavioral scoring
# entirely).
_FLAT_WEIGHT_EVENTS = {
    InteractionType.WISHLIST_ADDED,
    InteractionType.PURCHASE,
    InteractionType.COMPLETED,
    InteractionType.LONG_READING_SESSION,
}


def _event_weight_sum_for_book(
    book_interactions: List[Interaction], config: RecommendationConfig
) -> float:
    """
    Sum the configured weight of each DISTINCT event type present for
    one book (a repeated event type contributes its weight once, not
    once per occurrence). For RATING, only the most recent rating is
    used if the user rated the book more than once — an old rating
    the user has since changed no longer reflects their opinion.
    """
    event_types_present = {i.interaction_type for i in book_interactions}
    weights = config.behavioral_event_weights
    total = 0.0

    if InteractionType.WISHLIST_ADDED in event_types_present:
        total += weights.add_to_wishlist
    if InteractionType.PURCHASE in event_types_present:
        total += weights.purchased
    if InteractionType.COMPLETED in event_types_present:
        total += weights.completed
    if InteractionType.LONG_READING_SESSION in event_types_present:
        total += weights.long_reading_session

    if InteractionType.RATING in event_types_present:
        rating_interactions = [
            i for i in book_interactions if i.interaction_type == InteractionType.RATING
        ]
        most_recent_rating = max(rating_interactions, key=lambda i: i.timestamp)
        total += config.rating_weights.for_rating(most_recent_rating.rating_value)

    return total


def _group_interactions_by_book(
    user_interactions: List[Interaction],
) -> Dict[str, List[Interaction]]:
    """
    Shared by calculate_behavioral_score and get_behavioral_evidence
    so both read interactions the same way instead of each
    re-implementing this grouping loop.
    """
    grouped: Dict[str, List[Interaction]] = {}
    for interaction in user_interactions:
        grouped.setdefault(interaction.book_id, []).append(interaction)
    return grouped


# def calculate_behavioral_score(
#     candidate_book: Book,
#     user_interactions: List[Interaction],
#     interacted_books: Dict[str, Book],
#     config: RecommendationConfig,
# ) -> Optional[float]:

#     evidence_list = get_behavioral_evidence(
#         candidate_book, user_interactions, interacted_books, config
#     )

#     return calculate_behavioral_score_from_evidence(evidence_list)


####### new
def calculate_behavioral_score(
    candidate_book: Book,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    config: RecommendationConfig,
    signals=None,
) -> Optional[float]:

    evidence_list = get_behavioral_evidence(
        candidate_book, user_interactions, interacted_books, config, signals
    )

    return calculate_behavioral_score_from_evidence(evidence_list)
############


class BehavioralEvidence(BaseModel):
    """
    Per-interacted-book detail behind a Behavioral contribution, used
    ONLY by why_recommended.py to pick concrete wording (e.g. "similar
    to books you've enjoyed" vs "shares themes with books you've
    wishlisted") — calculate_behavioral_score never needs this level
    of detail, it only needs the final aggregated number.
    """

    interacted_book: Book
    interaction_types: List[InteractionType]
    metadata_similarity: float
    # None in Phase 1 — see semantic_similarity.py. why_recommended.py
    # must treat a None here the same way everywhere else does: this
    # book's evidence is metadata-only until real embeddings exist.
    semantic_similarity: Optional[float]
    contribution: float

    model_config = ConfigDict(frozen=True)


# def get_behavioral_evidence(
#     candidate_book: Book,
#     user_interactions: List[Interaction],
#     interacted_books: Dict[str, Book],
#     config: RecommendationConfig,
# ) -> List[BehavioralEvidence]:
#     """
#     Return evidence for every interacted book that contributed
#     (nonzero event weight) to this candidate's Behavioral score,
#     sorted by contribution descending (strongest evidence first).

#     This recomputes metadata/semantic similarity separately from
#     calculate_behavioral_score (which gets its combined value from
#     book_similarity()) — a small amount of duplicate computation, kept
#     deliberately simple rather than restructuring book_similarity()
#     to expose its raw components, given the catalog size here.
#     """
#     interactions_by_book = _group_interactions_by_book(user_interactions)
#     evidence_list: List[BehavioralEvidence] = []

#     for book_id, book_interactions in interactions_by_book.items():
#         interacted_book = interacted_books.get(book_id)
#         if interacted_book is None:
#             continue

#         event_weight_sum = _event_weight_sum_for_book(book_interactions, config)
#         if event_weight_sum == 0.0:
#             continue

#         components = get_book_similarity_components(interacted_book, candidate_book, config)

#         contribution = (event_weight_sum * components["combined_similarity"])

#         evidence_list.append(
#                     BehavioralEvidence(
#                             interacted_book=interacted_book,
#                                     interaction_types=list({
#                                               interaction.interaction_type
#                                               for interaction in book_interactions
#                                     }),
#         metadata_similarity=components["metadata_similarity"],
#         semantic_similarity=components["semantic_similarity"],
#         contribution=contribution,
#                     )
#         )

#     evidence_list.sort(key=lambda evidence: evidence.contribution, reverse=True)
#     return evidence_list


######## new
def get_behavioral_evidence(
    candidate_book: Book,
    user_interactions: List[Interaction],
    interacted_books: Dict[str, Book],
    config: RecommendationConfig,
    signals=None,
) -> List[BehavioralEvidence]:
    """
    Return evidence for every interacted book that contributed
    (nonzero event weight) to this candidate's Behavioral score,
    sorted by contribution descending (strongest evidence first).

    When `signals` is given, the semantic component of each pair comes
    from retrieval (0.0 = never retrieved) instead of a fresh numpy
    cosine, so the pipeline no longer computes every pair twice.
    """
    interactions_by_book = _group_interactions_by_book(user_interactions)
    evidence_list: List[BehavioralEvidence] = []

    for book_id, book_interactions in interactions_by_book.items():
        interacted_book = interacted_books.get(book_id)
        if interacted_book is None:
            continue

        event_weight_sum = _event_weight_sum_for_book(book_interactions, config)
        if event_weight_sum == 0.0:
            continue

        if signals is None:
            semantic_override = _UNSET
        else:
            semantic_override = signals.semantic_for_book_pair(
                book_id, candidate_book.book_id
            )

        components = get_book_similarity_components(
            interacted_book,
            candidate_book,
            config,
            semantic_override=semantic_override,
        )

        contribution = event_weight_sum * components["combined_similarity"]

        evidence_list.append(
            BehavioralEvidence(
                interacted_book=interacted_book,
                interaction_types=list(
                    {
                        interaction.interaction_type
                        for interaction in book_interactions
                    }
                ),
                metadata_similarity=components["metadata_similarity"],
                semantic_similarity=components["semantic_similarity"],
                contribution=contribution,
            )
        )

    evidence_list.sort(key=lambda evidence: evidence.contribution, reverse=True)
    return evidence_list
#############

def calculate_behavioral_score_from_evidence(
    evidence_list: List[BehavioralEvidence],
) -> Optional[float]:
    # Reuse the already calculated evidence instead of recalculating similarity.
    positive_contributions = [
        evidence.contribution
        for evidence in evidence_list
        if evidence.contribution > 0
    ]

    negative_contributions = [
        evidence.contribution
        for evidence in evidence_list
        if evidence.contribution <= 0
    ]

    if not positive_contributions and not negative_contributions:
        return None

    positive_avg = (
        sum(positive_contributions) / len(positive_contributions)
        if positive_contributions
        else 0.0
    )

    penalty = (
        abs(sum(negative_contributions) / len(negative_contributions))
        if negative_contributions
        else 0.0
    )

    raw_score = positive_avg - penalty
    return max(0.0, min(1.0, raw_score))