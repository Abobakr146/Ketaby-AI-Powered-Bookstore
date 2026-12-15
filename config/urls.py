from django.conf import settings
from django.contrib import admin
from django.urls import path

from apps.graphql.context import CustomGraphQLView

urlpatterns = [
    path('admin/', admin.site.urls),
    path(
        'graphql/',
        CustomGraphQLView.as_view(graphiql=settings.DEBUG),
        name="graphql"
    )
]
