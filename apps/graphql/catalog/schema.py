import graphene

from .types import BookType
from .resolvers import resolve_book, resolve_books

class CatalogQueries:
    books = graphene.List(
        BookType,
        limit = graphene.Int(default_value=20),
        offset = graphene.Int(default_value=0)
    )

    book = graphene.Field(
        BookType,
        id = graphene.UUID(required=True)
    )
    
    @staticmethod
    def resolve_books(root, info, offset, limit):
        return resolve_books(info, offset, limit)

    @staticmethod
    def resolve_book(root, info, id):
        return resolve_book(info, id)