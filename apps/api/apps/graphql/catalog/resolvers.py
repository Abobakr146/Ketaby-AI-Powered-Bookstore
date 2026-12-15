from django.db import models

from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Category
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

from .filters import apply_books_filters
from .sorters import apply_books_sort


def _published_books():
    # Review aggregates annotated once here (single query) and read back by
    # BookType resolvers as ``_avg_rating`` / ``_review_count`` attributes.
    return (
        Book.objects.filter(status=BookStatus.PUBLISHED)
        .select_related("publisher", "language")
        .prefetch_related("author", "category")
        .annotate(
            _avg_rating=models.Avg(
                "reviews__rating", filter=models.Q(reviews__status="published")
            ),
            _review_count=models.Count(
                "reviews__id",
                filter=models.Q(reviews__status="published"),
                distinct=True,
            ),
        )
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
    return qs[offset:offset + limit]


def resolve_book(info, id):
    return _published_books().filter(id=id).first()


def resolve_categories(info):
    return Category.objects.all().order_by("name")


def resolve_authors(info):
    return Author.objects.all().order_by("name")


def resolve_book_reviews(info, book_id):
    return (
        Review.objects.filter(book_id=book_id, status=ReviewStatus.PUBLISHED)
        .select_related("user")
        .order_by("-created_at")
    )
