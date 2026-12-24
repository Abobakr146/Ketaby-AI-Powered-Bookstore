# Ketaby — AI-Powered Bookstore (monorepo)

Ketaby is a bookstore storefront with a Django/Graphene API and a React
frontend. This repository is organized as a monorepo:

```
.
├── apps/
│   ├── api/        # Django backend (was the repo root on `ecommerce`)
│   │   ├── config/         # Django settings (base/dev/prod) + URL routing
│   │   ├── apps/           # Django apps: core, accounts, catalog, reviews,
│   │   │                   #   cart, orders, billing, graphql
│   │   ├── manage.py
│   │   └── requirements.txt
│   └── web/        # Vite + React storefront (from `aliragy-patch-2`, refactored)
│       └── src/
│           ├── components/ # Header, Footer, BookCard, BookCover, ConciergeChat, ...
│           ├── context/    # StoreContext (books, bag, wishlist, auth, chat)
│           ├── data/       # Static UI content (mood shelves, journal fallback)
│           ├── lib/        # GraphQL -> UI book normalization, pricing, moods
│           ├── pages/      # Home, Discover, Book, Bag, Checkout, SignIn, Shelf, Concierge
│           └── services/   # api.js (GraphQL/auth client), recommend.js (concierge)
├── data/           # ETL scripts + exported Supabase CSV/JSON (from aliragy-patch-2)
├── services/
│   └── semantic-search/  # pgvector semantic search over Supabase (optional, heavy deps)
├── docs/           # digital-bookstore-guide.md
├── .env.example    # every environment variable, explained
└── package.json    # root convenience scripts (dev:web / build:web / dev:api)
```

Branch provenance: backend history is `ecommerce`; the frontend and the
`data/` + `semantic_search/` code came from `aliragy-patch-2` and were
refactored into `apps/web` (see below). Everything lives on `ecommerce` now.

## Quick start

### Local database (Docker Postgres, recommended)

```bash
docker compose up -d db        # Postgres 16 on 127.0.0.1:5433 (volume: ketaby_pgdata)
```

`docker-compose.yml` defines only the database; the API and web app run on
the host. Point Django at it via `apps/api/.env`:

```
DATABASE_URL=postgresql://ketaby:ketaby@127.0.0.1:5433/ketaby
```

(credentials are local-dev defaults — override with `POSTGRES_*` env vars
when running Compose and update `DATABASE_URL` to match).

### Backend (apps/api)

```bash
python3 -m venv .venv && source .venv/bin/activate   # from repo root or apps/api
pip install -r apps/api/requirements.txt
cd apps/api
python manage.py migrate
python manage.py seed_journal             # journal Issue 01 article
python manage.py import_books_from_csv    # 10 books from the Supabase CSV export in data/
# ...or import the same 10 live from Supabase (see next section)
python manage.py runserver 127.0.0.1:8000
```

Without `DATABASE_URL` the API uses SQLite (`apps/api/db.sqlite3`). Set
`DATABASE_URL` in `apps/api/.env` to use Postgres (Docker above, or
Supabase) instead. `DJANGO_SECRET_KEY` is required outside dev
(`config/settings/dev.py` — the default used by `manage.py` — provides an
insecure dev fallback). Verified setup: Docker Postgres with the 10
Supabase-imported books, API on `:8000`.

### Import books from Supabase

The Supabase Postgres database holds the source catalogue in
`public.books` (+ `public.authors`, `public.topics`,
`public.related_subjects` and the `books_*` join tables; see the ETL
scripts under `data/etl/`):

```bash
cd apps/api
SUPABASE_DATABASE_URL='postgresql://postgres:<password>@db.klqxfvepuhawgicowoso.supabase.co:5432/postgres' \
  python manage.py import_books_from_supabase [--dry-run] [--limit N]
```

This reads `public.books` and upserts each book into the Django catalog
(title, description, authors, topics/related subjects as categories,
source average rating/count in `meta_data`). It is idempotent (matched by
the deterministic slug `supabase-<book_id>`). If `DATABASE_URL` points at
the same Supabase Postgres, the import writes `catalog_*` tables in that
database. The command refuses placeholder passwords (`[YOUR-PASSWORD]`).
Put `SUPABASE_DATABASE_URL=...` in `apps/api/.env` (git-ignored — never in
the tracked `.env.example`) and the command picks it up automatically.

Note: `db.<ref>.supabase.co` is IPv6-only, so on IPv4-only networks the
direct connection cannot resolve. The command detects that and falls back
to the Supabase pooler (`aws-0/aws-1-<region>.pooler.supabase.com:6543`,
user `postgres.<ref>`), discovering the region by authentication probe.
Verified live: 10 books imported from project `klqxfvepuhawgicowoso`
(region `aws-1-eu-west-1`) and re-running creates no duplicates.

Covers: Supabase's `cover_url` points at a private Backblaze bucket (401),
so the importer probes it and, when unreachable, falls back to the
publisher's public cover service by ISBN (Springer:
`media.springernature.com/w1200/springer-static/cover/book/<isbn>.jpg (1200×1811px)`),
storing the original in `meta_data.source_cover_url`. The storefront
renders the real cover image when `coverUrl` is present and falls back to
its generated text cover for books without one.

Pricing: Supabase has no price column, so books without an explicit price
are assigned a stable fallback list price ($29.99–$54.99) at import time;
existing prices are preserved on re-import and can be edited in Django
admin / the DB.

> ⚠️ A live import needs the real Supabase database password (Supabase
> dashboard → Project Settings → Database). Until then,
> `import_books_from_csv` imports the cached export
> (`data/etl/books_database_csv_etl/results/books_database.csv`, 10 books).

### Frontend (apps/web)

```bash
cd apps/web
npm install
cp ../../.env.example .env.local   # optional: uncomment VITE_API_URL there
npm run dev                        # http://localhost:5174 (5174, not 5173 — see vite.config.js)
npm run build                       # production bundle in dist/
```

Or from the repo root: `npm run dev:web` / `npm run build:web` / `npm run dev:api`.

## How frontend and backend are linked

- **Catalogue (real):** `StoreContext` loads books from the GraphQL
  `books` query (`apps/api` `/graphql/`, proxied by Vite / CSRF token flow
  in `src/services/api.js`) and normalizes them in `src/lib/books.js`.
  There is no bundled placeholder catalogue: if the API is unreachable the
  shelves stay empty and the UI shows an error notice. Book detail,
  search/filter/sort, ratings (annotated review aggregates, falling back to
  import metadata) all work off the loaded catalogue. Server-side
  `books(search:, category_slug:, language_code:, format:, min_rating:, sort:)`
  is also implemented.
- **Auth (real):** `/api/auth/register|signin|signout|me/` (Django session
  cookie). Sign-in/sign-up pages call these; the header/shelf reflect the
  session. Google sign-in is implemented (OAuth 2.0 Authorization Code flow,
  see below); password-reset is not configured and says so.
- **Reviews (real):** `bookReviews` query + `createReview` mutation
  (sign-in required to publish; signed-out notes stay on the device).
- **Bag/wishlist:** guest state persisted in `localStorage`.
- **Checkout (real):** `createOrder` mutation records the order (items,
  prices, FOLIO10 promo, 8% tax) server-side for API books; any local-only
  items are labelled as such. Card inputs are display-only and are never
  sent to/stored by the server.
- **Concierge:** keyword scoring over the loaded catalogue
  (`src/services/recommend.js`, generalizing the original hard-coded
  demo branches). The pgvector semantic-search service in
  `services/semantic-search/` is the planned upgrade and is not yet wired
  into the API.

Shelf data is real: reading-list status/rating/finished-date per book
(`UserBook`), stats and reading DNA derived from it, latest note = the
reader's newest review, preferences/profile stored on the user.
The journal section/modal reads `JournalArticle` rows (seeded Issue 01;
bundled text only as an offline fallback).
Still not wired: password reset (no mail credentials — the UI says so),
server-side cart sync (the bag is a persisted guest cart; checkout posts a
real order), and the pgvector semantic-search concierge upgrade.

## Google sign-in

Email/password auth works with no configuration. Google sign-in needs OAuth
credentials:

1. In the [Google Cloud console](https://console.cloud.google.com/apis/credentials)
   create an **OAuth client ID** of type *Web application*.
2. Add `http://localhost:5174/api/auth/google/callback/` to **Authorized
   redirect URIs** (it must match `GOOGLE_REDIRECT_URI` exactly).
3. Put the credentials in `apps/api/.env`:

   ```
   GOOGLE_CLIENT_ID=...apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=...
   ```

4. Restart the API. The button on the sign-in page then starts the flow
   instead of reporting that it is unconfigured.

The implementation lives in `apps/api/apps/accounts/google.py` and adds no
new dependencies: it exchanges the authorization code for an access token and
reads the profile from Google's OpenID Connect userinfo endpoint, so no local
JWT signature verification is needed. Accounts are linked to an existing
password account only when Google reports `email_verified`, and Google-created
accounts get an unusable password. Run `python manage.py migrate` after
pulling this change (it adds `accounts.User.google_id`).

To test without touching the real Google endpoints:

```bash
cd apps/api && python manage.py test apps.accounts
```

## API surface (apps/api)

- `GET /api/health/` — `{status, publishedBooks}`
- `GET /api/csrf/` — sets the CSRF cookie for the SPA
- `POST /api/newsletter/` — store a newsletter signup `{email}`
- `POST /api/auth/register/`, `.../signin/`, `.../signout/` · `GET /api/auth/me/`
  (payload includes parsed `preferences`)
- `GET /api/auth/google/status/` · `/login/` · `/callback/` — Google OAuth 2.0
- `POST /graphql/` — queries: `books`, `book`, `categories`, `authors`,
  `bookReviews`, `journalArticles`, `myReadingList`, `myReviews`;
  mutations: `createReview`, `createOrder` (incl. server-side `FOLIO10`
  promo), `setReadingStatus`, `removeReadingStatus`,
  `updatePreferences`, `updateProfile`
- Django admin at `/admin/`

GraphiQL is served at `/graphql/` when `DEBUG` is on (dev settings).
