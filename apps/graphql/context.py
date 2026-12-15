from graphene_django.views import GraphQLView
from graphql_sync_dataloaders import DeferredExecutionContext

from apps.graphql.catalog.dataloaders import make_review_summary_loader


class CustomGraphQLView(GraphQLView):
    execution_context_class = DeferredExecutionContext

    def get_context(self, request):
        request.review_summary_loader = make_review_summary_loader()

        return request
