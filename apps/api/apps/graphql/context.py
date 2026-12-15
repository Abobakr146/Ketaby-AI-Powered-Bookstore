from graphene_django.views import GraphQLView


class CustomGraphQLView(GraphQLView):
    """GraphQL view using the session-authenticated request as context.

    Review aggregates are annotated onto the books queryset in
    ``apps.graphql.catalog.resolvers`` (single SQL query), so no deferred
    DataLoader execution context is needed. (The previous
    ``graphql_sync_dataloaders`` DeferredExecutionContext masked all field
    errors behind a graphql-core signature mismatch.)
    """

    pass
