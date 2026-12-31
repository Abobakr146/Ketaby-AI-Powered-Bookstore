from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from apps.accounts import views as account_views
from apps.accounts.google import google_callback, google_login, google_status
from apps.catalog import views as catalog_views
from apps.core.admin_spa import admin_spa
from apps.core.views import csrf_cookie, health, newsletter_subscribe
from apps.graphql.context import CustomGraphQLView
from apps.library import views as library_views

urlpatterns = [
    path('api/health/', health, name="health"),
    path('api/csrf/', csrf_cookie, name="csrf-cookie"),
    path('api/newsletter/', newsletter_subscribe, name="newsletter-subscribe"),
    # Backblaze B2 cover redirects (public covers only; PDFs are never served
    # through this legacy route — use the protected reader delivery endpoint).
    path('api/b2/<slug:slug>/cover/', catalog_views.b2_cover, name="b2-cover"),
    # Protected PDF reader delivery (session + short-lived reader ticket).
    path(
        'api/reader/assets/<uuid:asset_id>/content/',
        library_views.reader_asset_content,
        name="reader-asset-content",
    ),
    path('api/auth/register/', account_views.register, name="auth-register"),
    path('api/auth/signin/', account_views.signin, name="auth-signin"),
    path('api/auth/signout/', account_views.signout, name="auth-signout"),
    path('api/auth/me/', account_views.me, name="auth-me"),
    # Google OAuth 2.0 (Authorization Code flow). See apps/accounts/google.py.
    path('api/auth/google/status/', google_status, name="auth-google-status"),
    path('api/auth/google/login/', google_login, name="auth-google-login"),
    path('api/auth/google/callback/', google_callback, name="auth-google-callback"),
    path('api/admin/', include('apps.admin_api.urls')),
    path(
        'graphql/',
        CustomGraphQLView.as_view(graphiql=settings.DEBUG),
        name="graphql"
    ),
]

# React admin owns /admin/. Django admin stays mounted at /django-admin/ as a
# transitional fallback; REACT_ADMIN_ENABLED=0 restores the old routing.
if getattr(settings, "REACT_ADMIN_ENABLED", True):
    urlpatterns += [
        path('django-admin/', admin.site.urls),
        re_path(r'^admin/$', admin_spa, name="admin-spa"),
        re_path(r'^admin/.*$', admin_spa, name="admin-spa-catchall"),
    ]
else:
    urlpatterns += [
        path('admin/', admin.site.urls),
    ]
