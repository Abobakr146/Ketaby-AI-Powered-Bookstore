from django.conf import settings
from django.contrib import admin
from django.urls import path

from apps.accounts import views as account_views
from apps.core.views import csrf_cookie, health, newsletter_subscribe
from apps.graphql.context import CustomGraphQLView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', health, name="health"),
    path('api/csrf/', csrf_cookie, name="csrf-cookie"),
    path('api/newsletter/', newsletter_subscribe, name="newsletter-subscribe"),
    path('api/auth/register/', account_views.register, name="auth-register"),
    path('api/auth/signin/', account_views.signin, name="auth-signin"),
    path('api/auth/signout/', account_views.signout, name="auth-signout"),
    path('api/auth/me/', account_views.me, name="auth-me"),
    path(
        'graphql/',
        CustomGraphQLView.as_view(graphiql=settings.DEBUG),
        name="graphql"
    )
]
