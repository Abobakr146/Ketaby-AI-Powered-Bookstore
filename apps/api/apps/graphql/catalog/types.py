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


class ReviewAuthorType(DjangoObjectType):
    """Public author fields only — never expose reviewer emails."""

    class Meta:
        model = User
        fields = ("id", "username", "first_name", "last_name")


class ReviewType(DjangoObjectType):
    user = graphene.Field(ReviewAuthorType)
    helpful_count = graphene.Int(required=True)
    viewer_marked_helpful = graphene.Boolean(required=True)

    def resolve_helpful_count(self, info):
        annotated = getattr(self, "_helpful_count", None)
        if annotated is not None:
            return annotated
        return self.helpful_votes.count()

    def resolve_viewer_marked_helpful(self, info):
        annotated = getattr(self, "_viewer_helpful", None)
        if annotated is not None:
            return annotated
        from apps.reviews.models import ReviewHelpfulVote

        user = getattr(info.context, "user", None)
        if not user or not user.is_authenticated:
            return False
        return ReviewHelpfulVote.objects.filter(review_id=self.id, user=user).exists()

    class Meta:
        model = Review
        fields = (
            "id",
            "rating",
            "title",
            "body",
            "status",
            "verified_purchase",
            "created_at",
            "updated_at",
            "user",
            "book",
        )


class RatingSummaryType(graphene.ObjectType):
    average = graphene.Float()
    total = graphene.Int(required=True)
    # Index 0 = 1 star, ..., index 4 = 5 stars.
    distribution = graphene.List(graphene.Int, required=True)


class ReviewSummaryKeywordType(graphene.ObjectType):
    """An Amazon-style clickable theme extracted from reader reviews."""

    label = graphene.String(required=True)
    sentiment = graphene.String(required=True)
    mention_count = graphene.Int(required=True)
    review_ids = graphene.List(graphene.NonNull(graphene.ID), required=True)


class ReviewSummaryType(graphene.ObjectType):
    summary = graphene.String(required=True)
    keywords = graphene.List(
        graphene.NonNull(ReviewSummaryKeywordType), required=True
    )
    review_count = graphene.Int(required=True)
    total_reviews = graphene.Int(required=True)
    average_rating = graphene.Float()
    source = graphene.String(required=True)
    generated_at = graphene.DateTime()


def _fallback_summary(book):
    """Aggregate query fallback for book instances without queryset annotation.

    Ketaby reviews only: import metadata ratings are never mixed into the
    storefront's own review totals.
    """
    from django.db import models as dj_models

    from apps.reviews.enums import ReviewStatus

    published = Review.objects.filter(
        book_id=book.id, status=ReviewStatus.PUBLISHED
    )
    agg = published.aggregate(
        total=dj_models.Count("id"), avg=dj_models.Avg("rating")
    )
    counts = {
        row["rating"]: row["count"]
        for row in published.values("rating").annotate(
            count=dj_models.Count("id")
        )
    }
    return {
        "total_reviews": agg["total"] or 0,
        "average_rating": agg["avg"],
        "distribution": [counts.get(star, 0) for star in range(1, 6)],
    }


def _summary_for(book):
    """Compute the Ketaby-only rating summary for a Book model instance."""
    # Fast path: aggregates annotated once in resolvers._published_books().
    # graphene-django passes the model instance as ``self`` to resolvers, so
    # helpers must be module-level rather than methods on BookType.
    if hasattr(book, "_review_count") and hasattr(book, "_avg_rating"):
        return {
            "total_reviews": book._review_count or 0,
            "average_rating": book._avg_rating,
            "distribution": [
                getattr(book, f"_star_{star}", 0) or 0
                for star in range(1, 6)
            ],
        }
    return _fallback_summary(book)


PRIVATE_METADATA_KEYS = {
    "pdf_url",
    "b2_pdf_file",
    "b2_pdf_url",
    "b2_pdf_size_bytes",
    "b2_pdf_size_human",
    "b2_cover_file",
    "b2_cover_url",
}


def public_book_metadata(meta):
    """Drop internal storage coordinates/URLs from public GraphQL metadata."""
    return {
        key: value
        for key, value in (meta or {}).items()
        if key not in PRIVATE_METADATA_KEYS and not str(key).startswith("b2_")
    }


class ReaderAccessType(graphene.ObjectType):
    owned = graphene.Boolean(required=True)
    can_read = graphene.Boolean(required=True)
    can_download = graphene.Boolean(required=True)
    has_pdf = graphene.Boolean(required=True)
    progress_page = graphene.Int()
    progress_bps = graphene.Int()


class BookType(DjangoObjectType):
    total_reviews = graphene.Int(required=True)
    average_rating = graphene.Float()
    rating_summary = graphene.Field(RatingSummaryType, required=True)
    reader_access = graphene.Field(ReaderAccessType)

    def resolve_reader_access(self, info):
        from apps.library.services.access import reader_access_summary

        cache = getattr(self, "_reader_access_cache", None)
        if cache is None or self.pk not in cache:
            user = getattr(info.context, "user", None)
            cache = reader_access_summary(user, [self.pk])
            self._reader_access_cache = cache
        data = cache[self.pk]
        return ReaderAccessType(
            owned=data["owned"],
            can_read=data["can_read"],
            can_download=data["can_download"],
            has_pdf=data["has_pdf"],
            progress_page=data["progress_page"],
            progress_bps=data["progress_bps"],
        )

    def resolve_meta_data(self, info):
        return public_book_metadata(self.meta_data)

    def resolve_total_reviews(self, info):
        return _summary_for(self)["total_reviews"]

    def resolve_average_rating(self, info):
        return _summary_for(self)["average_rating"]

    def resolve_rating_summary(self, info):
        summary = _summary_for(self)
        return RatingSummaryType(
            average=summary["average_rating"],
            total=summary["total_reviews"],
            distribution=summary["distribution"],
        )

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
