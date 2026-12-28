import graphene

from apps.graphql.cart import CartMutations, CartQueries
from apps.graphql.catalog.schema import CatalogQueries
from apps.graphql.content import ContentQueries
from apps.graphql.mutations import CatalogMutations
from apps.graphql.orders import OrderQueries
from apps.graphql.reader import ReaderMutations, ReaderQueries
from apps.graphql.reading import ReadingMutations, ReadingQueries
from apps.graphql.recommendations import RecommendationQueries


class Query(CatalogQueries, ContentQueries, ReadingQueries, ReaderQueries, CartQueries, OrderQueries, RecommendationQueries, graphene.ObjectType):
    pass


class Mutation(CatalogMutations, ReadingMutations, ReaderMutations, CartMutations, graphene.ObjectType):
    pass


schema = graphene.Schema(query=Query, mutation=Mutation)
