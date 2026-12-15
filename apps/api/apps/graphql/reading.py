import json
from datetime import date

import graphene
from graphene_django import DjangoObjectType
from graphql import GraphQLError

from apps.accounts.enums import ReadingStatus
from apps.accounts.models import User, UserBook
from apps.catalog.models import Book
from apps.reviews.models import Review

from .catalog.types import BookType, ReviewType, UserType


def _require_user(info):
    user = getattr(info.context, "user", None)
    if not user or not user.is_authenticated:
        raise GraphQLError("Sign in to use your reading list.")
    return user


class UserBookType(DjangoObjectType):
    book = graphene.Field(BookType)
    created_at = graphene.DateTime()
    updated_at = graphene.DateTime()
    finished_date = graphene.Date()

    class Meta:
        model = UserBook
        fields = ("id", "status", "rating")


class ReadingQueries:
    my_reading_list = graphene.List(UserBookType)
    my_reviews = graphene.List(ReviewType)

    @staticmethod
    def resolve_my_reading_list(root, info):
        user = _require_user(info)
        return (
            UserBook.objects.filter(user=user)
            .select_related("book")
            .order_by("-updated_at")
        )

    @staticmethod
    def resolve_my_reviews(root, info):
        user = _require_user(info)
        return (
            Review.objects.filter(user=user)
            .select_related("book", "user")
            .order_by("-created_at")
        )


class SetReadingStatus(graphene.Mutation):
    entry = graphene.Field(UserBookType)

    class Arguments:
        book_id = graphene.UUID(required=True)
        status = graphene.String(required=True)
        rating = graphene.Int()
        finished_date = graphene.String()

    @staticmethod
    def mutate(root, info, book_id, status, rating=None, finished_date=None):
        user = _require_user(info)
        if status not in ReadingStatus.values:
            raise GraphQLError(f"Unknown reading status: {status}")
        if rating is not None and not 1 <= rating <= 5:
            raise GraphQLError("Rating must be between 1 and 5.")
        book = Book.objects.filter(id=book_id).first()
        if book is None:
            raise GraphQLError("Book not found.")
        parsed_date = None
        if finished_date:
            try:
                parsed_date = date.fromisoformat(finished_date)
            except ValueError:
                raise GraphQLError("finishedDate must be YYYY-MM-DD.")
        entry, _created = UserBook.objects.update_or_create(
            user=user,
            book=book,
            defaults={
                "status": status,
                "rating": rating,
                "finished_date": parsed_date,
            },
        )
        return SetReadingStatus(entry=entry)


class RemoveReadingStatus(graphene.Mutation):
    ok = graphene.Boolean(required=True)

    class Arguments:
        book_id = graphene.UUID(required=True)

    @staticmethod
    def mutate(root, info, book_id):
        user = _require_user(info)
        UserBook.objects.filter(user=user, book_id=book_id).delete()
        return RemoveReadingStatus(ok=True)


class UpdatePreferences(graphene.Mutation):
    user = graphene.Field(UserType)

    class Arguments:
        preferences = graphene.String(required=True)

    @staticmethod
    def mutate(root, info, preferences):
        user = _require_user(info)
        try:
            parsed = json.loads(preferences or "{}")
        except json.JSONDecodeError:
            raise GraphQLError("preferences must be a JSON object string.")
        if not isinstance(parsed, dict):
            raise GraphQLError("preferences must be a JSON object string.")
        user.preferences = json.dumps(parsed)
        user.save(update_fields=["preferences", "updated_at"])
        return UpdatePreferences(user=user)


class UpdateProfile(graphene.Mutation):
    user = graphene.Field(UserType)

    class Arguments:
        first_name = graphene.String(required=True)
        last_name = graphene.String(required=True)
        email = graphene.String(required=True)

    @staticmethod
    def mutate(root, info, first_name, last_name, email):
        user = _require_user(info)
        email = email.strip().lower()
        if User.objects.filter(email=email).exclude(pk=user.pk).exists():
            raise GraphQLError("An account with that email already exists.")
        user.first_name = first_name.strip()
        user.last_name = last_name.strip()
        user.email = email
        user.save(update_fields=["first_name", "last_name", "email", "updated_at"])
        return UpdateProfile(user=user)


class ReadingMutations:
    set_reading_status = SetReadingStatus.Field()
    remove_reading_status = RemoveReadingStatus.Field()
    update_preferences = UpdatePreferences.Field()
    update_profile = UpdateProfile.Field()
