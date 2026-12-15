import graphene

from apps.graphql.catalog.schema import CatalogQueries
from apps.graphql.content import ContentQueries
from apps.graphql.mutations import CatalogMutations
from apps.graphql.reading import ReadingMutations, ReadingQueries


class Query(CatalogQueries, ContentQueries, ReadingQueries, graphene.ObjectType):
    pass


class Mutation(CatalogMutations, ReadingMutations, graphene.ObjectType):
    pass


schema = graphene.Schema(query=Query, mutation=Mutation)
