"""GraphQL queries for recommendations and personalized book previews.

- ``recommendations(limit)`` — personalized ranking from the recommendation
  engine branch, using the signed-in reader's shelf/reviews/orders/cart and
  stated reading preferences.
- ``whyRecommended(bookId)`` — structured reasons + readable explanation for
  a recommended title (LLM with deterministic fallback).
- ``personalizedPreview(bookId, language)`` — LLM-written preview linking a
  book to the reader's history (stable error when the LLM is not configured).
"""

from __future__ import annotations

import logging

import graphene
from graphql import GraphQLError

from apps.catalog.models import Book
from apps.recommendations.preview import (
    PreviewBookNotFound,
    PreviewInputError,
    PreviewUnavailable,
    generate_personalized_preview,
)
from apps.recommendations.service import (
    RecommendationInputError,
    RecommendationNotFound,
    RecommendationUnavailable,
    explain_recommendation,
    get_recommendations,
)

from .catalog.resolvers import _attach_reader_access, _published_books
from .catalog.types import BookType

logger = logging.getLogger(__name__)


def _error(message, code):
    raise GraphQLError(message, extensions={"code": code})


def _require_user(info):
    user = getattr(info.context, "user", None)
    if (
        not user
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
    ):
        _error("Sign in to use recommendations.", "UNAUTHENTICATED")
    return user


def _enum_value(value):
    return value.value if hasattr(value, "value") else str(value)


class RecommendationReasonType(graphene.ObjectType):
    reason_type = graphene.String(required=True)
    contribution = graphene.Float(required=True)
    matched_topics = graphene.List(
        graphene.NonNull(graphene.String), required=True
    )
    matched_related_subjects = graphene.List(
        graphene.NonNull(graphene.String), required=True
    )
    matched_authors = graphene.List(
        graphene.NonNull(graphene.String), required=True
    )
    matched_goals = graphene.List(
        graphene.NonNull(graphene.String), required=True
    )
    related_book_title = graphene.String()
    related_interaction_types = graphene.List(
        graphene.NonNull(graphene.String), required=True
    )
    rating_score = graphene.Float()


def _reason_type(reason) -> RecommendationReasonType:
    return RecommendationReasonType(
        reason_type=_enum_value(reason.reason_type),
        contribution=float(reason.contribution),
        matched_topics=list(reason.matched_topics or []),
        matched_related_subjects=list(reason.matched_related_subjects or []),
        matched_authors=list(reason.matched_authors or []),
        matched_goals=list(reason.matched_goals or []),
        related_book_title=reason.related_book_title,
        related_interaction_types=[
            _enum_value(item)
            for item in (reason.related_interaction_types or [])
        ],
        rating_score=reason.rating_score,
    )


class RecommendationItemType(graphene.ObjectType):
    book = graphene.Field(BookType, required=True)
    rank = graphene.Int(required=True)
    score = graphene.Float()
    source = graphene.String(required=True)
    reasons = graphene.List(
        graphene.NonNull(RecommendationReasonType), required=True
    )


class RecommendationResultType(graphene.ObjectType):
    items = graphene.List(graphene.NonNull(RecommendationItemType), required=True)
    user_state = graphene.String(required=True)
    algorithm_version = graphene.String(required=True)


class RecommendationExplanationType(graphene.ObjectType):
    book = graphene.Field(BookType, required=True)
    source = graphene.String()
    reasons = graphene.List(
        graphene.NonNull(RecommendationReasonType), required=True
    )
    explanation = graphene.String(required=True)


class PersonalizedPreviewType(graphene.ObjectType):
    book = graphene.Field(BookType, required=True)
    preview = graphene.String(required=True)
    language = graphene.String(required=True)


def _annotated_book(book) -> Book:
    """Fetch the catalog-annotated instance when possible for BookType."""
    queryset = _published_books().filter(pk=book.pk)
    found = queryset.first()
    return found or book


class RecommendationQueries:
    recommendations = graphene.Field(
        RecommendationResultType,
        limit=graphene.Int(default_value=6),
    )
    why_recommended = graphene.Field(
        RecommendationExplanationType,
        book_id=graphene.UUID(required=True),
    )
    personalized_preview = graphene.Field(
        PersonalizedPreviewType,
        book_id=graphene.UUID(required=True),
        language=graphene.String(),
    )

    @staticmethod
    def resolve_recommendations(root, info, limit=6):
        user = _require_user(info)
        try:
            bundle = get_recommendations(user, limit=limit)
        except RecommendationInputError as exc:
            _error(str(exc), "BAD_USER_INPUT")
        except RecommendationUnavailable as exc:
            _error(str(exc), "RECOMMENDATIONS_UNAVAILABLE")
        except Exception as exc:  # noqa: BLE001 - keep API errors stable
            logger.exception("Unexpected recommendation failure")
            _error(
                "Recommendations are temporarily unavailable.",
                "RECOMMENDATIONS_UNAVAILABLE",
            )

        # Fetch the annotated, published catalog instances once for BookType
        # (rating summaries, reader access flags).
        ids = [
            bundle.reader.book_models[str(item.book_id)].pk
            for item in bundle.result.items
            if str(item.book_id) in bundle.reader.book_models
        ]
        annotated = {
            str(book.pk): book
            for book in _published_books().filter(pk__in=ids)
        }
        books = list(annotated.values())
        if books:
            _attach_reader_access(info, books)

        items = []
        for item in bundle.result.items:
            book = annotated.get(str(item.book_id))
            if book is None:
                continue
            items.append(
                RecommendationItemType(
                    book=book,
                    rank=item.rank,
                    score=item.score,
                    source=item.source,
                    reasons=[_reason_type(reason) for reason in item.reasons],
                )
            )
        return RecommendationResultType(
            items=items,
            user_state=str(bundle.result.user_state),
            algorithm_version=str(bundle.result.algorithm_version),
        )

    @staticmethod
    def resolve_why_recommended(root, info, book_id):
        user = _require_user(info)
        try:
            bundle = explain_recommendation(user, book_id)
        except RecommendationNotFound as exc:
            _error(str(exc), "BOOK_NOT_FOUND")
        except RecommendationUnavailable as exc:
            _error(str(exc), "RECOMMENDATIONS_UNAVAILABLE")
        except Exception:  # noqa: BLE001
            logger.exception("Unexpected why-recommended failure")
            _error(
                "Recommendations are temporarily unavailable.",
                "RECOMMENDATIONS_UNAVAILABLE",
            )

        book = _annotated_book(bundle.book)
        _attach_reader_access(info, [book])
        return RecommendationExplanationType(
            book=book,
            source=bundle.source,
            reasons=[_reason_type(reason) for reason in bundle.reasons],
            explanation=bundle.explanation,
        )

    @staticmethod
    def resolve_personalized_preview(root, info, book_id, language=None):
        user = _require_user(info)
        try:
            bundle = generate_personalized_preview(
                user, book_id, language=language
            )
        except PreviewBookNotFound as exc:
            _error(str(exc), "BOOK_NOT_FOUND")
        except PreviewInputError as exc:
            _error(str(exc), "BAD_USER_INPUT")
        except PreviewUnavailable as exc:
            _error(str(exc), "PERSONALIZED_PREVIEW_UNAVAILABLE")
        except Exception:  # noqa: BLE001
            logger.exception("Unexpected personalized preview failure")
            _error(
                "Personalized previews are temporarily unavailable.",
                "PERSONALIZED_PREVIEW_UNAVAILABLE",
            )

        book = _annotated_book(bundle.book)
        _attach_reader_access(info, [book])
        return PersonalizedPreviewType(
            book=book,
            preview=bundle.preview,
            language=bundle.language,
        )
