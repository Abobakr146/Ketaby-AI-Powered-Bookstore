import graphene
from graphene_django import DjangoObjectType

from apps.catalog.models import Author, Book, Publisher


class AuthorType(DjangoObjectType):
    class Meta:
        model = Author
        fields = ("id", "name")

class PublisherType(DjangoObjectType):
    class Meta:
        model = Publisher
        fields = ("id", "name")

class BookType(DjangoObjectType):
    total_reviews = graphene.Int(required=True)
    average_rating = graphene.Float()

    def resolve_total_reviews(self, info):
        return info.context.review_summary_loader.load(self.id).then(
            lambda s: s["total_reviews"]
        )

    def resolve_average_rating(self, info):
        return info.context.review_summary_loader.load(self.id).then(
            lambda s: s["average_rating"]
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
            "edition",
            "publication_date",
            "cover_url",
            "drm_protected"
        )