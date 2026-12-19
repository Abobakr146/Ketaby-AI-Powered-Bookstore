# Given books that already have a final score (from scoring/final_score.py),
# this file sorts them highest-first and take the top K.
#
# Ties are broken by book_id (ascending). It matters for
# reproducibility (the same versions/configuration/
# seed must reproduce the same evaluation result)
#
# Exact floating-point score ties are relatively uncommon, so this tie-breaker
# is unlikely to noticeably affect the user experience.

from typing import List, Tuple

from ai_features.schemas.book import Book


def rank_and_limit(
    scored_books: List[Tuple[Book, float]], limit: int
) -> List[Tuple[Book, float]]:
    """
    Sort books by final score, highest first.
    If scores are equal, put the book with the smaller book_id first.
    Return only the top `limit` books.
    """
    sorted_books = sorted(scored_books, key=lambda pair: (-pair[1], pair[0].book_id))
    return sorted_books[:limit]