import graphene
from graphene_django import DjangoObjectType

from apps.accounts.models import User
from apps.catalog.models import Author, Book, Category, Publisher
from apps.core.models import Language
from apps.reviews.models import Review


class AuthorType(DjangoObjectType):
    class Meta:
        model = Author
        fields = ("id", "name", "about")


class PublisherType(DjangoObjectType):
    class Meta:
        model = Publisher
        fields = ("id", "name", "about", "website_url")


class CategoryType(DjangoObjectType):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class LanguageType(DjangoObjectType):
    class Meta:
        model = Language
        fields = ("code", "name")


class UserType(DjangoObjectType):
    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "preferences")


class ReviewType(DjangoObjectType):
    class Meta:
        model = Review
        fields = ("id", "rating", "title", "body", "created_at", "user", "book")


def _fallback_summary(book, meta):
    """Aggregate query fallback for book instances without queryset annotation."""
    from django.db import models as dj_models

    from apps.reviews.enums import ReviewStatus

    agg = Review.objects.filter(
        book_id=book.id, status=ReviewStatus.PUBLISHED
    ).aggregate(total=dj_models.Count("id"), avg=dj_models.Avg("rating"))
    return {
        "total_reviews": agg["total"] or meta.get("source_num_ratings") or 0,
        "average_rating": agg["avg"]
        if agg["avg"] is not None
        else meta.get("source_average_rating"),
    }


class BookType(DjangoObjectType):
    total_reviews = graphene.Int(required=True)
    average_rating = graphene.Float()

    def resolve_total_reviews(self, info):
        # Module-level helpers: graphene-django passes the model instance
        # as ``self`` to resolvers, so Type-class helpers are unreachable.
        # Fast path: aggregates annotated in resolvers._published_books().
        meta = self.meta_data or {}
        annotated = getattr(self, "_review_count", None)
        if annotated:
            return annotated
        if hasattr(self, "_review_count") and hasattr(self, "_avg_rating"):
            # Queryset-annotated with zero reviews: fall back to import meta.
            return meta.get("source_num_ratings") or 0
        return _fallback_summary(self, meta)["total_reviews"]

    def resolve_average_rating(self, info):
        meta = self.meta_data or {}
        annotated = getattr(self, "_avg_rating", None)
        if annotated is not None:
            return annotated
        if hasattr(self, "_avg_rating"):
            return meta.get("source_average_rating")
        return _fallback_summary(self, meta)["average_rating"]

    class Meta:
        model = Book
        fields = (
            "id",
            "title",
            "slug",
            "isbn",
            "description",
            "author",
            "publisher",
            "language",
            "category",
            "edition",
            "publication_date",
            "cover_url",
            "drm_protected",
            "price",
            "page_count",
            "format",
            "stock",
            "meta_data",
        )
