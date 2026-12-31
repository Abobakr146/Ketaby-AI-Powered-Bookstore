import logging

from django.db import models
from django.db.models import Exists, OuterRef
from graphql import GraphQLError

from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Category
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote

from .filters import apply_books_filters
from .sorters import apply_books_sort

logger = logging.getLogger(__name__)


def _published_books():
    # Review aggregates annotated once here (single query) and read back by
    # BookType resolvers as ``_avg_rating`` / ``_review_count`` / ``_star_N``.
    published = models.Q(reviews__status="published")
    annotations = {
        "_avg_rating": models.Avg("reviews__rating", filter=published),
        "_review_count": models.Count(
            "reviews__id", filter=published, distinct=True
        ),
    }
    for star in range(1, 6):
        annotations[f"_star_{star}"] = models.Count(
            "reviews__id",
            filter=published & models.Q(reviews__rating=star),
            distinct=True,
        )
    return (
        Book.objects.filter(status=BookStatus.PUBLISHED)
        .select_related("publisher", "language")
        .prefetch_related("author", "category")
        .annotate(**annotations)
    )


def resolve_books(info, offset, limit, search=None, category_slug=None, language_code=None, format=None, min_rating=None, sort=None):
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    qs = _published_books()
    qs = apply_books_filters(
        qs,
        search=search,
        category_slug=category_slug,
        language_code=language_code,
        format=format,
        min_rating=min_rating,
    )
    qs = apply_books_sort(qs, sort=sort)
    books = list(qs[offset:offset + limit])
    _attach_reader_access(info, books)
    return books


def resolve_semantic_search(info, query, limit=10, threshold=None):
    from apps.catalog.services.semantic_search import (
        DEFAULT_SIMILARITY_THRESHOLD,
        SemanticSearchError,
        SemanticSearchInputError,
        semantic_search_hits,
    )

    try:
        hits = semantic_search_hits(
            query,
            limit=limit,
            similarity_threshold=(
                DEFAULT_SIMILARITY_THRESHOLD if threshold is None else threshold
            ),
        )
    except SemanticSearchInputError as exc:
        raise GraphQLError(str(exc), extensions={"code": "BAD_USER_INPUT"}) from exc
    except SemanticSearchError as exc:
        raise GraphQLError(
            str(exc), extensions={"code": "SEMANTIC_SEARCH_UNAVAILABLE"}
        ) from exc

    if not hits:
        return []
    ordered_ids = [hit.book_id for hit in hits]
    books_by_id = {
        book.id: book for book in _published_books().filter(id__in=ordered_ids)
    }
    books = [books_by_id[book_id] for book_id in ordered_ids if book_id in books_by_id]
    _attach_reader_access(info, books)
    return books


def resolve_book(info, id):
    book = _published_books().filter(id=id).first()
    if book is not None:
        _attach_reader_access(info, [book])
    return book


def resolve_review_summary(info, book_id):
    book = Book.objects.filter(
        id=book_id, status=BookStatus.PUBLISHED
    ).first()
    if book is None:
        raise GraphQLError(
            "Book not found.", extensions={"code": "BOOK_NOT_FOUND"}
        )
    try:
        from apps.reviews.summary import get_review_summary

        return get_review_summary(book)
    except Exception:  # noqa: BLE001 - summaries are progressive enhancement
        logger.exception("Review summary failed for book %s", book_id)
        return None


def _attach_reader_access(info, books):
    from apps.graphql.reader import attach_reader_access

    attach_reader_access(books, getattr(info.context, "user", None))
    return books


def resolve_categories(info):
    return Category.objects.all().order_by("name")


def resolve_authors(info):
    return Author.objects.all().order_by("name")


REVIEW_SORTS = {
    "newest": "-created_at",
    "oldest": "created_at",
    "highest": "-rating",
    "lowest": "rating",
    "helpful": "-_helpful_count",
}


def resolve_book_reviews(
    info, book_id, rating=None, sort=None, limit=20, offset=0
):
    if rating is not None and not 1 <= rating <= 5:
        raise GraphQLError("Rating filter must be between 1 and 5.")
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    user = getattr(info.context, "user", None)
    annotations = {
        "_helpful_count": models.Count("helpful_votes", distinct=True),
    }
    if user and user.is_authenticated:
        annotations["_viewer_helpful"] = Exists(
            ReviewHelpfulVote.objects.filter(
                review_id=OuterRef("pk"), user=user
            )
        )
    qs = (
        Review.objects.filter(
            book_id=book_id, status=ReviewStatus.PUBLISHED
        )
        .select_related("user", "book")
        .annotate(**annotations)
    )
    if rating is not None:
        qs = qs.filter(rating=rating)
    order_by = REVIEW_SORTS.get(sort or "newest") or REVIEW_SORTS["newest"]
    return qs.order_by(order_by, "-created_at")[offset:offset + limit]
