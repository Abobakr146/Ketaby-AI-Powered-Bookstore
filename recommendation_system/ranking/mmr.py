# # This file applies Maximum Marginal Relevance (MMR) diversity
# # re-ranking AFTER relevance scoring. It iteratively builds the final list: at each step, it picks
# # whichever remaining candidate has the best trade-off between
# # relevance and NOT being too similar to books already picked.
# #
# # Re-ranks scored book recommendations to balance relevance (how well a book matches the user)
# # with diversity (avoiding books too similar to those already selected), while preserving
# # each book's original relevance score.
# #
# # RECOMMENDATION PIPELINE:
# # scoring/final_score.py
# #          ↓
# # ranking/rank_and_limit.py
# #          ↓
# # ranking/mmr.py
# #          ↓
# # Final Recommendations

# from typing import Dict, List, Optional, Tuple

# from ..config.recommendation_config import RecommendationConfig
# from ai_features.schemas.book import Book
# from ..scoring.similarity_methods.metadata_similarity import metadata_similarity
# # old: from scoring.similarity_methods.book_similarity import book_similarity



# def _respects_author_cap(
#     book: Book,
#     author_counts: Dict[str, int],
#     max_same_author: Optional[int],
# ) -> bool:
#     """
#     Check whether selecting this book would respect the configured
#     maximum number of books allowed per author.

#     This is a SOFT cap: the caller can ignore it if no remaining
#     candidates satisfy the limit, so we can still fill the result list.
#     """

#     # If no author limit is configured, every book passes this check.
#     if max_same_author is None:
#         return True

#     # Check every author of the book.
#     # strip() removes surrounding whitespace, and lower() makes the
#     # comparison case-insensitive.
#     # get(author, 0) returns the number of already-selected books by
#     # this author, or 0 if the author has not appeared yet.
#     #
#     # Every author must currently have fewer books than the configured
#     # maximum; otherwise, this book does not respect the cap.
#     return all(
#         author_counts.get(author.strip().lower(), 0) < max_same_author
#         for author in book.authors
#     )


# #######new
# def _diversity_similarity(book_a: Book, book_b: Book) -> float:
#     """
#     Metadata-only similarity used as MMR's diversity penalty.

#     Deliberately separate from book_similarity(): semantic similarity
#     belongs to relevance (it arrives from retrieval), while diversity is
#     a metadata question — same topics, same related subjects. Blending
#     the two made a book's diversity penalty depend on whether retrieval
#     happened to return it.

#     Argument order matters. metadata_similarity() normalises by its
#     SECOND argument, so `book_b` must be the already-selected book and
#     `book_a` the candidate: the score answers "what fraction of the
#     selected book's metadata does this candidate cover?" — the same
#     direction the old book_similarity(book, selected_book) call used.
#     """
#     topics = metadata_similarity(book_a.topics, book_b.topics)

#     related_subjects = metadata_similarity(
#         book_a.related_subjects,
#         book_b.related_subjects,
#     )

#     return (topics + related_subjects) / 2
# ############


# def apply_mmr(
#     scored_candidates: List[Tuple[Book, float]],
#     limit: int,
#     config: RecommendationConfig,
# ) -> List[Tuple[Book, float]]:
#     """
#     Re-rank already-scored and eligible books to balance relevance
#     and diversity, returning up to `limit` (book, original_score) pairs.

#     MMR selects the next book using:
#         MMR = lambda * relevance
#               - (1 - lambda) * max_similarity_to_selected

#     `max_similarity_to_selected` is metadata-only (topics and related
#     subjects). Semantic similarity never enters this formula: it is
#     already part of `relevance`, through retrieval.

#     A higher relevance score favors a book, while greater similarity
#     to already-selected books penalizes it.

#     The returned score is the ORIGINAL relevance score from
#     scoring/final_score.py, not the internal MMR score. MMR changes
#     the selection order, but does not replace the original score.
#     """

#     # Read the MMR settings from the central configuration.
#     # lambda_ controls the trade-off between relevance and diversity:
#     # values closer to 1 favor relevance; values closer to 0 favor diversity.
#     lambda_ = config.mmr.lambda_

#     # Maximum number of selected books allowed per author.
#     max_same_author = config.mmr.max_same_author_in_results

#     # Work on a copy so we can remove candidates without modifying
#     # the caller's original list.
#     remaining = list(scored_candidates)

#     # Stores the selected (book, original_relevance_score) pairs
#     # in the order chosen by the MMR algorithm.
#     selected: List[Tuple[Book, float]] = []

#     # Tracks how many books have been selected for each normalized author.
#     # Example: {"jane austen": 2}
#     author_counts: Dict[str, int] = {}

#     # Select one book per iteration until we reach the requested limit
#     # or run out of candidates.
#     while remaining and len(selected) < limit:

#         # Prefer candidates that respect the author cap.
#         # pair[0] is the Book object; pair[1] is its original score.
#         capped_pool = [
#             pair
#             for pair in remaining
#             if _respects_author_cap(
#                 pair[0], author_counts, max_same_author
#             )
#         ]

#         # The author cap is SOFT, not strict.
#         # If no remaining candidate respects the cap, use all remaining
#         # candidates instead of stopping early and returning fewer books.
#         # This fallback is useful when the available catalog is limited
#         # or the remaining books share authors already at the cap.
#         pool = capped_pool if capped_pool else remaining

#         # These variables track the best candidate in the current round.
#         # None means we have not evaluated any candidate yet.
#         best_pair = None
#         best_mmr_score = None

#         # Evaluate each candidate in the current pool.
#         for book, relevance in pool:

#             # If books have already been selected, compare this candidate
#             # with every selected book and find its maximum similarity.
#             # The maximum is used to penalize a candidate that is very
#             # similar to even one book already in the recommendation list.
#             if selected:
#                 max_similarity_to_selected = max(
#                     _diversity_similarity(book, selected_book)  # old: book_similarity(....)
#                     for selected_book, _ in selected
#                 )

#             else:
#                 # For the first selection, there are no previously
#                 # selected books to compare against, so the diversity
#                 # penalty is initialized to zero.
#                 max_similarity_to_selected = 0.0

#             # Calculate the candidate's internal MMR score.
#             # Higher relevance increases the score.
#             # Greater similarity to selected books decreases the score.
#             #
#             # This MMR score is used only to choose the next book.
#             mmr_score = (
#                 lambda_ * relevance
#                 - (1 - lambda_) * max_similarity_to_selected
#             )

#             # Keep the candidate if it has a higher MMR score than
#             # the best candidate evaluated so far.
#             #
#             # If two candidates have exactly equal MMR scores, the first
#             # one encountered remains selected because we use ">" rather
#             # than ">=". Therefore, tied results can depend on pool order.
#             if best_mmr_score is None or mmr_score > best_mmr_score:
#                 best_mmr_score = mmr_score

#                 # Preserve the ORIGINAL relevance score in the result.
#                 # Do not replace it with the internal MMR score.
#                 best_pair = (book, relevance)

#         # Add the best candidate to the final list and remove it from
#         # the remaining candidates so it cannot be selected again.
#         selected.append(best_pair)
#         remaining.remove(best_pair)

#         # Update the author counts after selecting the book.
#         # This ensures subsequent iterations apply the author cap
#         # using the latest selection history.
#         #
#         # A multi-author book increments the count for every author.
#         for author in best_pair[0].authors:
#             normalized_author = author.strip().lower()

#             author_counts[normalized_author] = (
#                 author_counts.get(normalized_author, 0) + 1
#             )

#     # Return the selected books in MMR selection order.
#     # Each book retains its original relevance score, not its MMR score.
#     # The list contains at most `limit` books, and may contain fewer
#     # if there were not enough eligible candidates.
#     return selected







#new
# This file applies Maximum Marginal Relevance (MMR) diversity
# re-ranking AFTER relevance scoring. It iteratively builds the final list: at each step, it picks
# whichever remaining candidate has the best trade-off between
# relevance and NOT being too similar to books already picked.
#
# Re-ranks scored book recommendations to balance relevance (how well a book matches the user)
# with diversity (avoiding books too similar to those already selected), while preserving
# each book's original relevance score.
#
# The "too similar" measure is METADATA-ONLY (topics, related subjects).
# Semantic similarity never enters this file: it belongs to relevance,
# where it arrives from top-k retrieval (preference.py / behavioral.py).
#
# RECOMMENDATION PIPELINE:
# scoring/final_score.py
#          ↓
# ranking/rank_and_limit.py
#          ↓
# ranking/mmr.py
#          ↓
# Final Recommendations

from typing import Dict, List, Optional, Tuple

from ..config.recommendation_config import RecommendationConfig
from ai_features.schemas.book import Book
from ..scoring.similarity_methods.metadata_similarity import metadata_similarity


def _respects_author_cap(
    book: Book,
    author_counts: Dict[str, int],
    max_same_author: Optional[int],
) -> bool:
    """
    Check whether selecting this book would respect the configured
    maximum number of books allowed per author.

    This is a SOFT cap: the caller can ignore it if no remaining
    candidates satisfy the limit, so we can still fill the result list.
    """

    # If no author limit is configured, every book passes this check.
    if max_same_author is None:
        return True

    # Check every author of the book.
    # strip() removes surrounding whitespace, and lower() makes the
    # comparison case-insensitive.
    # get(author, 0) returns the number of already-selected books by
    # this author, or 0 if the author has not appeared yet.
    #
    # Every author must currently have fewer books than the configured
    # maximum; otherwise, this book does not respect the cap.
    return all(
        author_counts.get(author.strip().lower(), 0) < max_same_author
        for author in book.authors
    )


def _diversity_similarity(book_a: Book, book_b: Book) -> float:
    """
    Metadata-only similarity used as MMR's diversity penalty.

    Deliberately separate from book_similarity(): semantic similarity
    belongs to relevance (it arrives from retrieval), while diversity is
    a metadata question — same topics, same related subjects. Blending
    the two made a book's diversity penalty depend on whether retrieval
    happened to return it.

    Argument order matters. metadata_similarity() normalises by its
    SECOND argument, so `book_b` must be the already-selected book and
    `book_a` the candidate: the score answers "what fraction of the
    selected book's metadata does this candidate cover?" — the same
    direction the old book_similarity(book, selected_book) call used.
    """
    topics = metadata_similarity(book_a.topics, book_b.topics)

    related_subjects = metadata_similarity(
        book_a.related_subjects,
        book_b.related_subjects,
    )

    return (topics + related_subjects) / 2


def apply_mmr(
    scored_candidates: List[Tuple[Book, float]],
    limit: int,
    config: RecommendationConfig,
) -> List[Tuple[Book, float]]:
    """
    Re-rank already-scored and eligible books to balance relevance
    and diversity, returning up to `limit` (book, original_score) pairs.

    MMR selects the next book using:
        MMR = lambda * relevance
              - (1 - lambda) * max_similarity_to_selected

    A higher relevance score favors a book, while greater similarity
    to already-selected books penalizes it. `max_similarity_to_selected`
    is metadata-only — no embeddings, no retrieval scores, no pairwise
    semantic comparison.

    The returned score is the ORIGINAL relevance score from
    scoring/final_score.py, not the internal MMR score. MMR changes
    the selection order, but does not replace the original score.
    """

    # Read the MMR settings from the central configuration.
    # lambda_ controls the trade-off between relevance and diversity:
    # values closer to 1 favor relevance; values closer to 0 favor diversity.
    lambda_ = config.mmr.lambda_

    # Maximum number of selected books allowed per author.
    max_same_author = config.mmr.max_same_author_in_results

    # Work on a copy so we can remove candidates without modifying
    # the caller's original list.
    remaining = list(scored_candidates)

    # Stores the selected (book, original_relevance_score) pairs
    # in the order chosen by the MMR algorithm.
    selected: List[Tuple[Book, float]] = []

    # Tracks how many books have been selected for each normalized author.
    # Example: {"jane austen": 2}
    author_counts: Dict[str, int] = {}

    # Select one book per iteration until we reach the requested limit
    # or run out of candidates.
    while remaining and len(selected) < limit:

        # Prefer candidates that respect the author cap.
        # pair[0] is the Book object; pair[1] is its original score.
        capped_pool = [
            pair
            for pair in remaining
            if _respects_author_cap(
                pair[0], author_counts, max_same_author
            )
        ]

        # The author cap is SOFT, not strict.
        # If no remaining candidate respects the cap, use all remaining
        # candidates instead of stopping early and returning fewer books.
        # This fallback is useful when the available catalog is limited
        # or the remaining books share authors already at the cap.
        pool = capped_pool if capped_pool else remaining

        # These variables track the best candidate in the current round.
        # None means we have not evaluated any candidate yet.
        best_pair = None
        best_mmr_score = None

        # Evaluate each candidate in the current pool.
        for book, relevance in pool:

            # If books have already been selected, compare this candidate
            # with every selected book and find its maximum similarity.
            # The maximum is used to penalize a candidate that is very
            # similar to even one book already in the recommendation list.
            if selected:
                max_similarity_to_selected = max(
                    _diversity_similarity(book, selected_book)
                    for selected_book, _ in selected
                )

            else:
                # For the first selection, there are no previously
                # selected books to compare against, so the diversity
                # penalty is initialized to zero.
                max_similarity_to_selected = 0.0

            # Calculate the candidate's internal MMR score.
            # Higher relevance increases the score.
            # Greater similarity to selected books decreases the score.
            #
            # This MMR score is used only to choose the next book.
            mmr_score = (
                lambda_ * relevance
                - (1 - lambda_) * max_similarity_to_selected
            )

            # Keep the candidate if it has a higher MMR score than
            # the best candidate evaluated so far.
            #
            # If two candidates have exactly equal MMR scores, the first
            # one encountered remains selected because we use ">" rather
            # than ">=". Therefore, tied results can depend on pool order.
            if best_mmr_score is None or mmr_score > best_mmr_score:
                best_mmr_score = mmr_score

                # Preserve the ORIGINAL relevance score in the result.
                # Do not replace it with the internal MMR score.
                best_pair = (book, relevance)

        # Add the best candidate to the final list and remove it from
        # the remaining candidates so it cannot be selected again.
        selected.append(best_pair)
        remaining.remove(best_pair)

        # Update the author counts after selecting the book.
        # This ensures subsequent iterations apply the author cap
        # using the latest selection history.
        #
        # A multi-author book increments the count for every author.
        for author in best_pair[0].authors:
            normalized_author = author.strip().lower()

            author_counts[normalized_author] = (
                author_counts.get(normalized_author, 0) + 1
            )

    # Return the selected books in MMR selection order.
    # Each book retains its original relevance score, not its MMR score.
    # The list contains at most `limit` books, and may contain fewer
    # if there were not enough eligible candidates.
    return selected