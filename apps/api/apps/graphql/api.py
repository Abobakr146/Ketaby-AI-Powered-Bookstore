import graphene

from apps.graphql.cart import CartMutations, CartQueries
from apps.graphql.catalog.schema import CatalogQueries
from apps.graphql.content import ContentQueries
from apps.graphql.mutations import CatalogMutations
from apps.graphql.orders import OrderQueries
from apps.graphql.reading import ReadingMutations, ReadingQueries


class Query(CatalogQueries, ContentQueries, ReadingQueries, CartQueries, OrderQueries, graphene.ObjectType):
    pass


class Mutation(CatalogMutations, ReadingMutations, CartMutations, graphene.ObjectType):
    pass


schema = graphene.Schema(query=Query, mutation=Mutation)
