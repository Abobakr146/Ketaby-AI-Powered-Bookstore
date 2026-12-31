import graphene

from .resolvers import (
    resolve_authors,
    resolve_book,
    resolve_book_reviews,
    resolve_books,
    resolve_categories,
    resolve_review_summary,
    resolve_semantic_search,
)
from .types import (
    AuthorType,
    BookType,
    CategoryType,
    ReviewSummaryType,
    ReviewType,
)


class CatalogQueries:
    books = graphene.List(
        BookType,
        limit=graphene.Int(default_value=20),
        offset=graphene.Int(default_value=0),
        search=graphene.String(),
        category_slug=graphene.String(),
        language_code=graphene.String(),
        format=graphene.String(),
        min_rating=graphene.Float(),
        sort=graphene.String(),
    )

    semantic_search = graphene.List(
        graphene.NonNull(BookType),
        query=graphene.String(required=True),
        limit=graphene.Int(default_value=10),
        threshold=graphene.Float(),
    )

    book = graphene.Field(
        BookType,
        id=graphene.UUID(required=True),
    )

    categories = graphene.List(CategoryType)
    authors = graphene.List(AuthorType)

    book_reviews = graphene.List(
        ReviewType,
        book_id=graphene.UUID(required=True),
        rating=graphene.Int(),
        sort=graphene.String(),
        limit=graphene.Int(default_value=20),
        offset=graphene.Int(default_value=0),
    )

    review_summary = graphene.Field(
        ReviewSummaryType,
        book_id=graphene.UUID(required=True),
    )

    @staticmethod
    def resolve_books(root, info, offset, limit, search=None, category_slug=None, language_code=None, format=None, min_rating=None, sort=None, **kwargs):
        return resolve_books(
            info,
            offset,
            limit,
            search=search,
            category_slug=category_slug,
            language_code=language_code,
            format=format,
            min_rating=min_rating,
            sort=sort,
        )

    @staticmethod
    def resolve_semantic_search(root, info, query, limit=10, threshold=None):
        return resolve_semantic_search(
            info, query, limit=limit, threshold=threshold
        )

    @staticmethod
    def resolve_book(root, info, id):
        return resolve_book(info, id)

    @staticmethod
    def resolve_categories(root, info):
        return resolve_categories(info)

    @staticmethod
    def resolve_authors(root, info):
        return resolve_authors(info)

    @staticmethod
    def resolve_book_reviews(
        root, info, book_id, rating=None, sort=None, limit=20, offset=0
    ):
        return resolve_book_reviews(
            info, book_id, rating=rating, sort=sort, limit=limit, offset=offset
        )

    @staticmethod
    def resolve_review_summary(root, info, book_id):
        return resolve_review_summary(info, book_id)
