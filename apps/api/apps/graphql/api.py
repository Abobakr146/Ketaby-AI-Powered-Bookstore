import graphene

from apps.graphql.catalog.schema import CatalogQueries
from apps.graphql.mutations import CatalogMutations


class Query(CatalogQueries, graphene.ObjectType):
    pass


class Mutation(CatalogMutations, graphene.ObjectType):
    pass


schema = graphene.Schema(query=Query, mutation=Mutation)
