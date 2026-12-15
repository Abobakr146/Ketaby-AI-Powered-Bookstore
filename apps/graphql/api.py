import graphene

from apps.graphql.catalog.schema import CatalogQueries


class Schema(CatalogQueries, graphene.ObjectType):
    pass

schema = graphene.Schema(query=Schema)
