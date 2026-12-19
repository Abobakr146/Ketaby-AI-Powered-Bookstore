# # This file computes the Top-rated signal: a Bayesian-adjusted rating
# # score that prevents a book with very few ratings (e.g. one 5-star
# # rating) from outranking a book with many ratings and a slightly
# # lower average. It is NOT personalized — it's the same score for
# # every user, unlike Preference/Behavioral.
# #
# # Formula: standard Bayesian average,
# #   bayesian_score = (C * global_avg + sum_of_ratings) / (C + num_ratings)
# # where C is a "confidence constant" — effectively how many
# # hypothetical average-rated reviews are added as a prior before the
# # book's real ratings are counted. A book with few real ratings stays
# # close to global_avg; a book with many real ratings is dominated by
# # its own average.
# #
# # A book with fewer ratings than `min_ratings_threshold` returns None
# # (a missing signal, spec section 11) rather than a punitive 0.0 —
# # not having enough ratings yet should not actively hurt a book's
# # score, it should just mean this signal doesn't weigh in for it.

# import statistics
# from typing import List, Optional

# from config.recommendation_config import BayesianRatingConfig, RecommendationConfig
# from ai_features.schemas.book import Book


# def compute_bayesian_rating_config(
#     all_books: List[Book], config: RecommendationConfig
# ) -> RecommendationConfig:
#     """
#     Derive global_avg_rating and confidence_constant from the actual
#     catalog instead of using fixed config numbers, and return a NEW
#     RecommendationConfig with bayesian_rating replaced accordingly
#     (calculate_top_rated_score itself is unchanged — it just reads
#     whatever bayesian_rating it's given).

#     This should be called ONCE per recommendation cycle (e.g. when
#     the cache is regenerated), not once per candidate book — it scans
#     every rated book in the catalog, which would be wasteful to
#     repeat per candidate.

#     - global_avg_rating: the weighted average rating across all rated
#       books, weighted by each book's num_ratings (so a book with
#       1000 ratings influences the global average far more than one
#       with a single rating) — not a plain average of each book's
#       average_rating, which would treat them equally.
#     - confidence_constant: the MEDIAN num_ratings across rated books
#       — "how many ratings does a typical book in this catalog have?"
#       Median is used instead of mean because a single book with an
#       unusually large number of ratings would otherwise skew the
#       mean and distort the confidence constant for every other book.

#     Falls back to the configured defaults (config.bayesian_rating) if
#     no book in the catalog has any ratings yet — there's no catalog
#     data to derive anything from.
#     """
#     rated_books = [b for b in all_books if b.num_ratings > 0]
#     if not rated_books:
#         return config

#     total_rating_sum = sum(b.average_rating * b.num_ratings for b in rated_books)
#     total_ratings_count = sum(b.num_ratings for b in rated_books)
#     computed_global_avg = total_rating_sum / total_ratings_count

#     computed_confidence = statistics.median(b.num_ratings for b in rated_books)

#     computed_bayesian_config = BayesianRatingConfig(
#         global_avg_rating=computed_global_avg,
#         confidence_constant=round(computed_confidence),
#         min_ratings_threshold=config.bayesian_rating.min_ratings_threshold,
#     )

#     return config.model_copy(update={"bayesian_rating": computed_bayesian_config})


# def calculate_top_rated_score(book: Book, config: RecommendationConfig) -> Optional[float]:
#     """
#     Compute the Top-rated signal score for one book. Returns None if
#     the book has fewer ratings than the configured minimum threshold.
#     Otherwise returns a Bayesian-adjusted score in [0, 1] (the raw
#     Bayesian average, which is on a 1-5 scale, normalized by /5).
#     """
#     bayesian_config = config.bayesian_rating

#     if book.num_ratings < bayesian_config.min_ratings_threshold:
#         return None

#     sum_of_ratings = book.average_rating * book.num_ratings
#     bayesian_score = (
#         bayesian_config.confidence_constant * bayesian_config.global_avg_rating
#         + sum_of_ratings
#     ) / (bayesian_config.confidence_constant + book.num_ratings)

#     return bayesian_score / 5.0


from typing import Optional

from ai_features.schemas.book import Book


def calculate_top_rated_score(book: Book) -> Optional[float]:
    """
    Calculate the Top-rated signal using the book's actual average rating.

    The database provides average_rating, so there is no need to
    calculate a Bayesian-adjusted rating.

    Returns:
        A normalized score between 0 and 1.
        None if the book has no ratings yet.
    """

    # A book without ratings has no Top-rated signal.
    if book.average_rating <= 0:
        return None

    # Normalize the 1–5 rating scale into a 0–1 score.
    return book.average_rating / 5.0