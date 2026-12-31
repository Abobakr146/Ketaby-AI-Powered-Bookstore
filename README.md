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
DB_TARGET=docker
DATABASE_URL_DOCKER=postgresql://ketaby:ketaby@127.0.0.1:5433/ketaby
```

Set `DB_TARGET=supabase` (with `SUPABASE_DATABASE_URL` in `apps/api/.env`)
to point the API at Supabase instead. Credentials above are local-dev defaults
— override with `POSTGRES_*` env vars when running Compose and update
`DATABASE_URL_DOCKER` to match.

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

`DB_TARGET` in `apps/api/.env` picks the Postgres (`docker` or `supabase`);
with `DB_TARGET` unset the API uses `DATABASE_URL` if set, otherwise SQLite
(`apps/api/db.sqlite3`). `DJANGO_SECRET_KEY` is required outside dev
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
the deterministic slug `supabase-<book_id>`). If `DB_TARGET=supabase`, the
import writes `catalog_*` tables in that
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

### Import PDFs and covers from Backblaze B2

The private bucket `ketaby-ai-bookstore` holds one `.pdf`, one `_cover.jpg`
and one `_metadata.json` per book (10 books). With `B2_KEY_ID`,
`B2_APPLICATION_KEY` and `B2_BUCKET_NAME` set in `apps/api/.env`:

```bash
cd apps/api
python manage.py import_books_from_backblaze [--dry-run]
```

It matches each PDF to its catalog book (by the `source_cover_url` basename,
ISBN, then title), sets `cover_url` to `/api/b2/<slug>/cover/`, and registers
each file as an immutable `DigitalAsset` (private B2 key, size, SHA-256)
rather than exposing a download URL. Covers redirect to a short-lived signed
B2 URL; PDFs are served only through the protected reader below. Credentials
never reach the browser.

### In-browser PDF reader

Signed-in customers with a placed/fulfilled order for a book that has a PDF
asset can read it at `/read/<bookUuid>` in a full-screen PDF.js reader with
continuous scrolling, text selection, page/zoom/fit controls, keyboard
shortcuts, outline, bookmarks, full-text page search, and resume progress.

```bash
cd apps/api
python manage.py migrate
python manage.py backfill_pdf_reader [--dry-run] [--skip-assets]
# or re-run the importer; both register missing DigitalAsset rows idempotently
```

- **Access:** entitlements are granted from signed-in orders, activated on
  `placed`/`fulfilled`, and revoked when an order is cancelled or a superuser
  revokes access in Django admin. Checkout for books with a PDF requires
  sign-in; physical-only orders can still be placed as a guest.
- **Protected delivery:** `readerSession` issues a short-lived signed ticket;
  `GET /api/reader/assets/<assetId>/content/` checks the session + ticket +
  live entitlement on every request and streams byte ranges from B2. The old
  anonymous `/api/b2/<slug>/download/` route and public download link are
  removed. `PDF_READER_ENABLED=0` (env) disables the reader endpoints and UI
  without restoring anonymous PDF access.
- **Library:** signed-in header icons open **My library** (every owned book,
  filterable by reading state and searchable, with read/continue actions),
  **My shelf & account**, and **My orders**. The shelf also shows a compact
  "Continue reading" strip.
- **GraphQL:** `readerSession`, `readingProgressSet`, `bookmarkCreate`,
  `bookmarkDelete`, `myBookmarks`, `continueReading`, `myLibrary`;
  `Book.readerAccess` exposes viewer-specific read state to the storefront.
- **Frontend:** PDF.js assets (worker, CMaps, standard fonts, WASM/ICC) are
  bundled locally under `apps/web/public/pdfjs/`; run `npm --prefix apps/web
  test`. Production static hosting must rewrite `/read/*` to `index.html`.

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
- **Reviews (real):** `bookReviews` query + `createReview` / `updateReview`
  mutations (sign-in required to publish; signed-out notes stay on the device).
  New and edited reviews are screened by the AI comments-moderation service
  (`ai_features/comments_moderation`, imported from
  `feature/comments-moderation`): `APPROVE` publishes immediately, `REVIEW`
  goes to the admin moderation queue, and `REJECT` is withheld from the
  storefront (`REVIEW_MODERATION_ENABLED=0` disables screening).
- **AI review summaries:** book pages show an Amazon-style "What readers are
  saying" card: an AI-written summary of the published reviews plus clickable
  keyword chips (e.g. *clear explanations*, *slow pacing*) with sentiment and
  mention counts. Selecting a chip filters the review list to the reviews that
  support that theme. See [AI review summaries](#ai-review-summaries).
- **Bag/wishlist:** guest state persisted in `localStorage`.
- **Checkout (real):** Ketaby is ebook-first: books default to the `ebook`
  format, each purchase is one personal licence requiring sign-in, and no
  shipping address or stock cap applies. `createOrder` records the order
  (items, prices, FOLIO10 promo, 8% tax) and immediately grants an active
  library entitlement so the ebook appears in **My library**; a PDF asset
  registered later is linked to that purchase automatically. Legacy physical
  formats keep their stock rules. Card inputs are display-only and are never
  sent to/stored by the server.
- **Book Finder & Discover search:** semantic search over the pgvector
  book-chunk embeddings (`services/semantic-search/`, top-15 chunk average,
  cosine similarity, 0.30 similarity threshold), exposed through the GraphQL
  `semanticSearch` query and wired into the Discover search box and Book Finder.
  Arabic queries are translated to English before embedding. If the ML
  dependencies or vector database are unavailable, the UI falls back to keyword
  scoring (`src/services/recommend.js` / local catalog haystack).
- **Recommendations:** signed-in readers get a **Recommended for you** shelf on
  the home page from the recommendation engine (`recommendation_system/`,
  imported from `recommendation-system`), with structured reasons / a "Why it's
  recommended" explanation on book pages. The Django bridge uses the local
  catalog and reader history (preferences, shelf, ratings/reviews, orders,
  cart, reading progress) instead of the OLAP `features` views, so no external
  analytics database is required.
- **Personalized previews:** each book page can show an AI-written paragraph
  tying the title to the reader's interests/history (`ai_features/personalized_preview/`,
  imported from `personalized-preview`). It needs an OpenAI-compatible LLM
  (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`); when unconfigured the UI hides
  the preview and the deterministic "why recommended" reasons still work.

Shelf data is real: reading-list status/rating/finished-date per book
(`UserBook`), stats and reading DNA derived from it, latest note = the
reader's newest review, preferences/profile stored on the user (including the
favorite subjects, favorite authors, and reading goals used for
recommendations/previews).
The journal section/modal reads `JournalArticle` rows (seeded Issue 01;
bundled text only as an offline fallback).
Still not wired: password reset (no mail credentials — the UI says so) and
server-side cart sync (the bag is a persisted guest cart; checkout posts a
real order).

## Semantic search

The pgvector service lives in `services/semantic-search/` (also mirrored as
`ai_features/semantic_search/` for the AI features layer). The Django API
bridges it to the published catalog through
`apps/api/apps/catalog/services/semantic_search.py` and exposes:

```graphql
query {
  semanticSearch(query: "thermal behavior in machine tools", limit: 10) {
    id title
  }
}
```

Hits come from Supabase `vector_schema.book_vectors` / `public.books` and are
mapped to Django catalog books by `meta_data.source_id` (title fallback).
Install the service dependencies and make sure the vector database is
configured:

```bash
pip install -r services/semantic-search/requirements.txt
# .env (repo root or apps/api): SUPABASE_DATABASE_URL=...
# optional override: SEMANTIC_SEARCH_DATABASE_URL=...
# optional offline switch: SEMANTIC_SEARCH_ENABLED=0
```

SQLite-only local development does not need the vector DB for the rest of the
site: without the ML dependencies/model the GraphQL query returns
`SEMANTIC_SEARCH_UNAVAILABLE` and the storefront automatically uses keyword
search instead. The first semantic query downloads the MiniLM model from
Hugging Face and is slower; subsequent queries reuse the loaded model.

## Recommendations & personalized previews

The integration wraps the two remote AI feature branches (already present in
this repo) behind a Django service layer:

- `apps/api/apps/recommendations/data.py` maps the Django catalog and the
  reader's `UserBook` shelf, reviews/ratings, orders/entitlements, server cart,
  and `ReadingProgress` rows to the shared `ai_features.schemas` contracts.
- `apps/api/apps/recommendations/service.py` runs
  `RecommendationService`/`generate_recommendations` with Django cache as the
  cache backend, and builds "Why Recommended" explanations from the structured
  reasons (LLM when configured, deterministic fallback otherwise).
- `apps/api/apps/recommendations/preview.py` builds the reader context and
  delegates to `ai_features.personalized_preview.PersonalizedPreviewService`.
- `apps/api/apps/graphql/recommendations.py` exposes:

```graphql
query {
  recommendations(limit: 6) {
    userState
    algorithmVersion
    items {
      rank source score
      book { id title }
      reasons { reasonType matchedTopics matchedAuthors relatedBookTitle }
    }
  }
  whyRecommended(bookId: "...") { source explanation reasons { reasonType } }
  personalizedPreview(bookId: "...", language: "English") { preview language }
}
```

All three queries require a signed-in session. `recommendations` returns a
stable `RECOMMENDATIONS_UNAVAILABLE` error if the engine/backend is disabled
(`RECOMMENDATIONS_ENABLED=0`). `personalizedPreview` returns
`PERSONALIZED_PREVIEW_UNAVAILABLE` when `PERSONALIZED_PREVIEW_ENABLED=0` or the
LLM/dependencies are not configured. `whyRecommended` always works: it uses
the LLM when configured and otherwise renders the structured reasons
deterministically.

Readers tune results in **My shelf → Reading preferences** with favorite
subjects/topics, favorite authors, and reading goals; these are stored in
`User.preferences` alongside language/format/pace/goal. Recommendations are
cached in Django's configured cache with a data fingerprint, so shelf, rating,
order, cart, and preference changes lazily refresh the list.

Install/configure the LLM only if you want written previews/explanations:

```bash
pip install -r requirements.txt   # pydantic, numpy, optional openai/redis
# apps/api/.env (or repo .env):
# LLM_BASE_URL=https://api.openai.com/v1
# LLM_API_KEY=...
# LLM_MODEL=...
# LLM_BASE_URL / LLM_API_KEY / LLM_MODEL are required for AI-written previews.
```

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

## AI review summaries

Book pages include a synthesized review summary and Amazon-style keyword
themes generated from the book's **published** Ketaby reviews:

- `ai_features/reviews_summary/` holds the prompts, Pydantic schemas, and
  `ReviewSummaryService`. It asks the shared LLM client for structured output
  (`SummaryDraft`: a 2–3 sentence balanced summary + 3–6 keyword themes with
  `positive` / `negative` / `mixed` / `neutral` sentiment and supporting review
  indices), then maps those indices back to review IDs. Review text is treated
  as untrusted data.
- `apps/api/apps/reviews/summary.py` bridges Django: it aggregates published
  reviews only (pending/rejected reviews are excluded), caps the prompt at the
  60 newest reviews, and caches the result in Django's cache keyed by a
  fingerprint of the book + published reviews. Adding, editing, deleting, or
  moderating a review automatically invalidates the cache entry.
- If no LLM is configured (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`) or the
  LLM call fails, the service falls back to a deterministic extractive summary
  (rating breakdown + frequent review terms as keyword chips) and labels it as
  a non-AI summary in the UI. `REVIEW_SUMMARIES_ENABLED=0` disables summaries
  entirely and the card is hidden.
- `apps/web/src/components/ReviewSummaryCard.jsx` renders the card and keyword
  chips; clicking a chip filters the reviews below using the keyword's
  supporting review IDs (click again or "Clear keyword filter" to reset).

```graphql
query ($bookId: UUID!) {
  reviewSummary(bookId: $bookId) {
    summary
    source # "ai" | "fallback"
    reviewCount
    totalReviews
    averageRating
    generatedAt
    keywords {
      label
      sentiment
      mentionCount
      reviewIds
    }
  }
}
```

`reviewSummary` returns `null` when summaries are disabled or the book has no
published reviews, and `BOOK_NOT_FOUND` for unknown/unpublished books.

`python manage.py test apps.reviews` covers the AI path (with a mocked LLM),
keyword review-ID mapping, cache invalidation, the deterministic fallback, and
the GraphQL contract.

## Automatic review moderation

Reviews submitted through `createReview` and edited through `updateReview`
are screened by the comments-moderation pipeline in
`ai_features/comments_moderation/` (from the `feature/comments-moderation`
branch). The adapter lives in `apps/api/apps/reviews/moderation.py`:

| Service decision | Review status | Visible on storefront |
| --- | --- | --- |
| `APPROVE` | `published` | Yes |
| `REVIEW` | `pending` | No — enters the `/admin/` queue |
| `REJECT` | `rejected` | No — reader can edit and resubmit |

Each review stores the human-readable `moderation_reason`, shown as the
**Moderation note** column in Django admin. Rating-only edits do not re-run
moderation; changing the title or body does.

Enable the AI pipeline:

```bash
pip install -r ai_features/comments_moderation/requirements.txt
# then set GEMINI_API_KEY=... in apps/api/.env (or
# ai_features/comments_moderation/.env) and restart the API
```

The Hugging Face models load lazily on the first moderated review, so Django
starts and tests run without them. If the ML dependencies, API key, or models
are unavailable (or anything in the backend fails), the review **fails closed**
to `pending` with a reason such as
`Automatic moderation unavailable (ModuleNotFoundError)` instead of being
published unmoderated. Set `REVIEW_MODERATION_ENABLED=0` in `apps/api/.env`
for offline development if you want reviews to publish without screening.

`python manage.py test apps.reviews` exercises the integration with the AI
backend mocked; the pure rule/decision helpers are tested directly.

## API surface (apps/api)

- `GET /api/health/` — `{status, publishedBooks}`
- `GET /api/csrf/` — sets the CSRF cookie for the SPA
- `POST /api/newsletter/` — store a newsletter signup `{email}`
- `POST /api/auth/register/`, `.../signin/`, `.../signout/` · `GET /api/auth/me/`
  (payload includes parsed `preferences`)
- `GET /api/auth/google/status/` · `/login/` · `/callback/` — Google OAuth 2.0
- `POST /graphql/` — queries: `books`, `book`, `semanticSearch`,
  `categories`, `authors`, `recommendations`, `whyRecommended`,
  `personalizedPreview`, `bookReviews`, `reviewSummary`, `journalArticles`,
  `myReadingList`, `myReviews`;
  mutations: `createReview`, `createOrder` (incl. server-side `FOLIO10`
  promo), `setReadingStatus`, `removeReadingStatus`,
  `updatePreferences`, `updateProfile`
- React admin at `/admin/` backed by the staff-only JSON API at `/api/admin/` (see below); the legacy Django admin stays at `/django-admin/` during the transition

GraphiQL is served at `/graphql/` when `DEBUG` is on (dev settings).

## Admin panel (`/admin/`)

The operations console at `/admin/` is a standalone React app (`apps/admin/`) backed by a staff-only JSON API (`/api/admin/`, `apps/api/apps/admin_api/`). It reuses the existing Django service layer (`transition_order`, catalog inventory services, review moderation, dashboard helpers), so stock restoration, permissions, and `LogEntry` audit logging are identical to the legacy Django admin. No new Python dependencies.

Create a superuser and staff groups first:

```bash
cd apps/api
python manage.py createsuperuser
python manage.py bootstrap_admin_groups   # idempotent staff groups
```

**Run the admin:**

- **Development:** `npm --prefix apps/admin install` once, then `npm run dev:admin` (Vite on `http://localhost:5175/admin/`, proxying `/api`, `/graphql`, `/media` to `:8000`) alongside `npm run dev:api`. Sign in with a staff account.
- **Production-style build:** `npm run build:admin` emits `apps/api/app/static/admin-app/` (git-ignored); Django serves the SPA shell at `/admin/` and the existing `collectstatic` pipeline publishes the hashed assets. (`http://localhost:5174/admin/` also works through the storefront Vite proxy once built.)
- **Rollback:** set `REACT_ADMIN_ENABLED=0` to route `/admin/` back to Django admin. The legacy Django admin also remains reachable at `/django-admin/` during the transition.

**What it covers** (parity with the previous Django admin):

- **Dashboard:** KPI cards (published books, low/out of stock, orders today / 7 days, pending reviews, newsletter subscribers; superuser-only gross revenue and user count), a 7-day order/revenue bar chart, and Latest Orders / Pending Reviews / Low Stock queues with nav badges.
- **Catalog:** book search/filter/sort/paginated list, cover thumbnails, stock badges; bulk publish/unpublish/block/draft plus confirmed `Set stock`, `Restock`, and `Set price` actions with previews and publish warnings; book create/edit with validation, slug read-only after creation, and superuser-only import-managed fields (`meta_data`, `drm_protected`, `subscription_eligible`); authors, categories, and publishers CRUD.
- **Orders:** searchable/filterable list, read-only checkout detail, `Mark placed`, `Mark fulfilled`, and `Cancel & restock` actions; transitions are validated and **cancelling restores `Book.stock` atomically exactly once** (checkout history stays read-only, deletion is superuser-only). Bulk transitions report per-order errors.
- **Reviews:** pending-first moderation queue, status/rating/verified/date filters, helpful-vote details, audited publish/pending/reject actions, superuser-only deletion, and the read-only **Moderation note** from the AI service.
- **Community (superuser-only):** users (contact fields, active/staff/superuser flags, group assignment, self-lockout protection), addresses CRUD, and a read-only helpful-votes list.
- **Access control:** reuses Django session auth + CSRF through a dedicated CSRF-protected `/api/admin/auth/login/`; every admin API endpoint re-checks `is_staff` and model permissions, and `/api/admin/me/` returns the UI capability map. Staff groups remain *Catalog & Orders Staff* (view/change on catalog, orders, reviews; no delete or accounts access) and *Moderators* (`view_review`, `change_review`). Accounts/address PII is superuser-only.

Run the admin tests:

```bash
cd apps/api && python manage.py test apps.admin_api apps.orders apps.catalog apps.reviews apps.core apps.accounts
npm run test:admin
```

See `docs/admin-react-rebuild-plan.md` for the React rebuild design and `docs/admin-panel-build-plan.md` for the server-side rules still enforced by both interfaces.
