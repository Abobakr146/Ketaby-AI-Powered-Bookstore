import os
from pathlib import Path
from urllib.parse import urlparse

try:
    from dotenv import load_dotenv

    _api_env_dir = Path(__file__).resolve().parent.parent.parent
    load_dotenv(_api_env_dir / ".env")
    # Repo-root .env provides shared secrets (e.g. GEMINI_API_KEY) without
    # overriding anything already set in apps/api/.env.
    load_dotenv(_api_env_dir.parent.parent / ".env")
except ImportError:  # pragma: no cover - dotenv is in requirements.txt
    pass

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ['DJANGO_SECRET_KEY']

# Automatic review moderation via ai_features/comments_moderation. Set to 0
# to skip screening and publish reviews immediately (e.g. offline dev).
REVIEW_MODERATION_ENABLED = os.environ.get(
    "REVIEW_MODERATION_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")

# AI-generated review summaries + keyword themes on book pages (GraphQL
# reviewSummary). Uses the shared LLM client when configured, with a
# deterministic extractive fallback. Set REVIEW_SUMMARIES_ENABLED=0 to hide
# the feature entirely.
REVIEW_SUMMARIES_ENABLED = os.environ.get(
    "REVIEW_SUMMARIES_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")

# Semantic search over Supabase pgvector book chunks (GraphQL semanticSearch).
# Set SEMANTIC_SEARCH_ENABLED=0 to disable it and keep the storefront on its
# keyword-search fallback without attempting to load the ML model.
SEMANTIC_SEARCH_ENABLED = os.environ.get(
    "SEMANTIC_SEARCH_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")

# Reader recommendations (recommendation-system branch) and AI-written
# personalized book previews (personalized-preview branch).
RECOMMENDATIONS_ENABLED = os.environ.get(
    "RECOMMENDATIONS_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")
PERSONALIZED_PREVIEW_ENABLED = os.environ.get(
    "PERSONALIZED_PREVIEW_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")

# Serve the React admin SPA at /admin/. Set REACT_ADMIN_ENABLED=0 to route
# /admin/ back to Django admin (which otherwise lives at /django-admin/).
REACT_ADMIN_ENABLED = os.environ.get(
    "REACT_ADMIN_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")

# Protected in-browser PDF reader. Set PDF_READER_ENABLED=0 to hide/disable the
# reader without reopening any anonymous PDF delivery route.
PDF_READER_ENABLED = os.environ.get(
    "PDF_READER_ENABLED", "1"
).strip().lower() not in ("0", "false", "no", "off")
PDF_READER_TICKET_TTL_SECONDS = int(
    os.environ.get("PDF_READER_TICKET_TTL_SECONDS", str(15 * 60))
)

DEBUG = False

ALLOWED_HOSTS = []

INSTALLED_APPS = [
    'apps.core.admin_config.KetabyAdminConfig',  # django.contrib.admin + KetabyAdminSite
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'apps.core',
    'apps.accounts',
    'apps.catalog',
    'apps.recommendations',
    'apps.reviews',
    'apps.cart',
    'apps.orders',
    'apps.library',
    'apps.reading',
    'apps.billing',
    'apps.admin_api',
    "graphene_django",
    "corsheaders",
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Choose the API's Postgres with DB_TARGET in apps/api/.env:
#   docker   -> DATABASE_URL_DOCKER (local Docker Postgres from docker-compose.yml)
#   supabase -> SUPABASE_DATABASE_URL
# With no DB_TARGET, a bare DATABASE_URL (or SQLite) is used as before.
_db_target = os.environ.get("DB_TARGET", "").strip().lower()
if _db_target == "docker":
    _database_url = os.environ.get("DATABASE_URL_DOCKER", "")
elif _db_target == "supabase":
    _database_url = os.environ.get("SUPABASE_DATABASE_URL", "")
elif _db_target:
    raise ValueError(
        f"Unknown DB_TARGET={_db_target!r}; expected 'docker' or 'supabase'."
    )
else:
    _database_url = os.environ.get("DATABASE_URL", "")

if _database_url:
    _parsed = urlparse(_database_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _parsed.path.lstrip("/") or "postgres",
            "USER": _parsed.username or "",
            "PASSWORD": _parsed.password or "",
            "HOST": _parsed.hostname or "",
            "PORT": _parsed.port or 5432,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Vite dev server (apps/web) talks to /graphql/ and /api/auth/ from another origin.
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,"
        "http://localhost:5175,http://127.0.0.1:5175",
    ).split(",")
    if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

AUTH_USER_MODEL = 'accounts.User'

# --- Google OAuth 2.0 sign-in -------------------------------------------------
# All four are optional: with GOOGLE_CLIENT_ID/SECRET unset the storefront's
# Google button reports that sign-in is not configured instead of crashing.
#
# GOOGLE_REDIRECT_URI must be registered verbatim in the Google Cloud console
# (Authorized redirect URIs). It defaults to the Vite dev-server origin so the
# callback stays SAME-ORIGIN as the storefront — that is what lets Django's
# session cookie survive the round trip through Google. Point it at your
# deployed origin in production.
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
GOOGLE_REDIRECT_URI = os.environ.get(
    'GOOGLE_REDIRECT_URI', 'http://localhost:5174/api/auth/google/callback/'
)
# Where to send the browser once the callback has established a session.
GOOGLE_POST_LOGIN_REDIRECT = os.environ.get(
    'GOOGLE_POST_LOGIN_REDIRECT', 'http://localhost:5174/'
)

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True

STATIC_URL = 'static/'

STATICFILES_DIRS = [BASE_DIR / 'app' / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = 'media/'

MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

GRAPHENE = {
    "SCHEMA": "apps.graphql.api.schema",
}