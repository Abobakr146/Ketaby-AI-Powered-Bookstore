# React Admin Rebuild Plan — Replace Django Admin with `apps/admin`

**Decision:** Rebuild `/admin/` as a standalone Vite + React SPA (`apps/admin`) backed by a staff-only JSON API (`/api/admin/`) that reuses the existing Django service layer. Django admin stays available at `/django-admin/` as a parity reference and rollback path until sign-off.
**Status:** Implemented — `apps/api/apps/admin_api/` (45 tests), `apps/admin/` (built to `apps/api/app/static/admin-app/`, Vitest suite), SPA shell at `/admin/`, and `/django-admin/` fallback are in place; no database migrations were needed. The recommended defaults from §10 were used: moderation-only review UI, user list/detail/access editing without password management, JS/JSX, and legacy admin retained as a fallback behind `REACT_ADMIN_ENABLED`.
**Relation to earlier plan:** Implements the Phase 3 direction ("custom React admin UI backed by a staff-only … API") deferred in `docs/admin-panel-build-plan.md`. All Phase 1 operational rules (permissions, stock restoration, audit logging) remain unchanged.

---

## 1. Goals and non-goals

**Goals**
- Full functional parity with the current Django admin for daily operations: dashboard, catalog/inventory (including bulk actions), order fulfillment with atomic restock, review moderation, taxonomy (`Author`/`Category`/`Publisher`), and superuser-only accounts/PII.
- Preserve every server-side guarantee: staff-only access, model permissions, restricted fields, `select_for_update` order transitions, `F()` stock updates, `LogEntry` audit trail.
- Same-origin session + CSRF auth (no new auth system, no tokens in `localStorage`).
- A clean, responsive, Ketaby-branded editing UI that never ships staff code in the storefront bundle.
- Leave a rollback path (`/django-admin/` behind a flag) until the React UI has passed parity and QA.

**Non-goals (this rebuild)**
- New domain features: refunds, payment/billing admin, `AdminAuditLog` model, CSV exports, journal/newsletter/Language/UserBook editors, analytics dashboards.
- Changes to the public GraphQL schema or storefront behaviour.
- New Python dependencies (no DRF, no admin skins).
- Replacing Django's permission/groups system — staff groups from `bootstrap_admin_groups` stay authoritative.

**Frontend stack:** React 18 + Vite 5 + Tailwind 3 + `lucide-react` (matching `apps/web`), JavaScript/JSX, plus `react-router-dom` for real URLs. No component library, no chart library (CSS/SVG bars like the current dashboard), no global state library.

---

## 2. Baseline to preserve

Current implementation (`apps/api`):

| Area | Current behaviour to carry over |
| --- | --- |
| Dashboard | `apps/core/admin_dashboard.py` (`get_dashboard_context`, `get_nav_counts`): published/low-stock/out-of-stock books, orders today/7d, pending reviews, subscribers; **superuser-only** gross revenue (cancelled excluded) + user count; 7-day trend; latest 10 orders, pending reviews, low-stock books; nav badges |
| Catalog | `apps/catalog/admin.py` + `apps/catalog/services/inventory.py`: book list with cover thumb, stock badge, categories; filters status/format/language/subscription_eligible/low-stock/missing-price; search title/isbn/slug/author/publisher (deduped); bulk publish/unpublish/block/draft and set stock / restock / set price; publish warning when `price is None` or `stock == 0`; slug read-only after create; non-superusers cannot edit `meta_data`, `drm_protected`, `subscription_eligible`; Author/Category/Publisher admins |
| Orders | `apps/orders/admin.py` + `apps/orders/services.py`: status-only edits; allowed transitions `pending → placed/cancelled`, `placed → fulfilled/cancelled`, `fulfilled`/`cancelled` terminal; **cancel restores `Book.stock` once** via row lock + `F()`; customer/address/amounts/items read-only; bulk mark placed / mark fulfilled / cancel & restock; delete superuser-only; order/customer search and date hierarchy |
| Reviews | `apps/reviews/admin.py` + `apps/reviews/services.py`: pending-first queue, filters status/verified_purchase/rating/created_at, search, helpful count, moderation note; audited publish/pending/reject actions; helpful-vote inline; delete superuser-only |
| Accounts | `apps/accounts/admin.py`: User and Address are **superuser-only even if perms are granted** (PII guard); other staff groups cannot see them |
| Auth/audit | Session cookie + CSRF; `bootstrap_admin_groups` creates *Catalog & Orders Staff* (view/change on catalog, orders, reviews only — no add/delete/accounts) and *Moderators* (view/change review). Every bulk action and transition writes `django.contrib.admin.models.LogEntry` |
| Serving | Django serves `/admin/` with custom templates (`apps/api/templates/admin/`) and CSS (`apps/api/app/static/admin/css/ketaby_admin.css`); `apps/web` Vite proxies `/admin`, `/static`, `/media`, `/api`, `/graphql` to `:8000` |

**Facts that shape the build:**
- `apps/web` is a JS/Tailwind Vite app with a state-based page switch (no router); it must not be the host for admin.
- Services currently emit UI feedback through `django.contrib.messages` and accept a Django `request` for `LogEntry`; the REST API needs structured warnings instead of messages.
- Admin-only policy (read-only fields, PII guard, delete guards, publish warnings) currently lives inside `ModelAdmin` classes and must be extracted so the API and legacy admin cannot drift.
- `.env`/settings: `STATICFILES_DIRS = [BASE_DIR / 'app' / 'static']`, `STATIC_ROOT = BASE_DIR / 'staticfiles'`; `CORS_ALLOWED_ORIGINS`/`CSRF_TRUSTED_ORIGINS` currently list ports 5173/5174 only.

---

## 3. Architecture

### 3.1 Separate app, not a storefront route

Create `apps/admin/` as its own Vite project. Mounting admin inside `apps/web` was rejected because:
- it would pull storefront context (catalogue, cart, auth, journal, chat) into admin screens and ship staff UI in the shopper bundle;
- `/admin/` is currently a Django-served URL and production deploys expect that route on the API/static origin;
- separate build/test/deploy lets us delete the Django admin independently.

Share only design tokens: `apps/admin/tailwind.config.js` mirrors the palette in `apps/web/tailwind.config.js` (`paper #F5F0E6`, `surface #FCFAF5`, `ink #26231D`, `ink-soft #5A5347`, `line #DBD1BF`, `forest #2F4A3C`, `forest-deep #243A2E`, `brass #D8BD8A`, `oxblood #7B3E34`) and the DM Sans/Fraunces/Newsreader fonts. A shared Tailwind preset can follow later if duplication hurts.

### 3.2 Serving and URLs

- **Dev:** `apps/admin` on port **5175** with Vite `base: '/admin/'`, proxying `/api`, `/graphql`, `/media` to `http://127.0.0.1:8000` (same proxy pattern as `apps/web`). Open `http://localhost:5175/admin/`. Add `http://localhost:5175` and `http://127.0.0.1:5175` to the default `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` in `apps/api/config/settings/base.py`.
- **Production:** `npm run build` emits to `apps/api/app/static/admin-app/` (git-ignored) with `base: '/static/admin-app/'` and `build.manifest: true`. `collectstatic` ships it through the existing static pipeline. A small view serves `apps/api/templates/admin_spa.html` for `/admin/` and every non-asset `/admin/*` path, reading `manifest.json` to inject the entry JS/CSS (no new Python dependency, no hard-coded hashed filenames). Static assets remain under `/static/admin-app/...`.
- **Rollback flag:** `REACT_ADMIN_ENABLED` (env, default `True` after cutover; `False` restores old routing). In `config/urls.py`:
  - enabled → `path('django-admin/', admin.site.urls)` + `re_path(r'^admin/$', admin_spa)` + `re_path(r'^admin/.*$', admin_spa)` after API routes;
  - disabled → original `path('admin/', admin.site.urls)`.
- **Dev server proxies:** remove `/admin` from `apps/web/vite.config.js` (or leave it pointing at Django, which serves the built SPA) and add `/django-admin` if staff want the fallback through `:5174`. The canonical admin dev URL is `:5175/admin/`.
- **Existing tests impacted:** `apps/core/tests.py` asserts `/admin/login/` in the anonymous redirect — update to `/django-admin/login/` (or make path assertions use `reverse("admin:login")`). Django admin URL names stay `admin:*` in both modes.
- **Keep `django.contrib.admin` installed** even after retiring the legacy UI, because `LogEntry` (audit trail) lives in that app.

### 3.3 Staff API: REST, not GraphQL

Use plain Django JSON views under `/api/admin/` in a new app `apps/api/apps/admin_api/` (no models, no migrations, no DRF):
- Endpoint-level permission checks are explicit and easy to audit/test; bulk actions, filters, pagination and file/CSV work later are simpler than Graphene fields.
- Staff data never enters the public GraphQL schema (the schema is shopper-facing and already exposed).
- Reuses existing service functions and Django's session/CSRF middleware. Views are ordinary function-based views with `@require_http_methods` and a shared `@staff_api` decorator — **not** `csrf_exempt` (unlike the storefront auth views).

---

## 4. Backend plan

### 4.1 Extract shared admin policy and warnings

New `apps/api/apps/core/admin_policy.py` (used by both `admin_api` and legacy `ModelAdmin`s):
- `is_staff_member(user)` → authenticated, active, `is_staff`.
- `require_perm(request, "catalog.change_book")` style helpers; `capabilities(user)` returns the UI capability map from `user.has_perm(...)` + `is_superuser`.
- `BOOK_IMPORT_FIELDS = ("meta_data", "drm_protected", "subscription_eligible")`; `book_editable_fields(user, obj)` / `validate_book_payload(user, data, instance)` enforcing: import fields superuser-only, `slug` read-only on edit, non-negative price/stock, `page_count >= 1`, `edition >= 1`, rating 1–5 etc.
- `accounts_allowed(user)` → `user.is_superuser` (hard superuser gate, matching `AdminPiiGuardTests`, independent of granted perms).
- `can_delete(user, model)` → superuser for `Order`/`Review`; `catalog.delete_book` (in practice superuser under the bootstrap groups) for `Book` etc.

Service adjustments (backwards-compatible):
- `apps/catalog/services/inventory.py`: add `publication_warnings(books)` (list of titles that are `price is None or stock == 0`) and a `BOOK_STATUS_VALUES`/target validation path; move `_warn_if_incomplete` logic out of `BookAdmin` to use it. Add a single `bulk_apply(ids, operation, value)` dispatcher returning `{updated, label, warnings}` that calls the existing `set_status`/`set_stock`/`restock`/`set_price` inside their existing transactions.
- `apps/orders/services.py`: add an optional `warnings: list[str] | None = None` parameter (or a small result object) so `_restore_stock` reports skipped deleted books without relying on `django.contrib.messages`; keep `request`-driven `LogEntry` and current call signature working for legacy admin/tests.
- `apps/reviews/services.py`: reuse `moderate_reviews` for single and bulk status changes; add a small `update_review_content(review, data)` helper only if content editing is kept (see open decisions).
- Leave `log_bulk_action` / `LogEntry` behaviour untouched.

### 4.2 Admin auth and session

| Endpoint | Behaviour |
| --- | --- |
| `POST /api/admin/auth/login/` | CSRF-protected. Accepts username or email + password (same lookup as `accounts.views.signin`). Rejects non-staff/inactive accounts with **403** without keeping a session. On success calls Django `login()` (rotates CSRF token) and returns the `/me/` payload |
| `POST /api/admin/auth/logout/` | CSRF-protected `logout()`; returns `{ok: true}` |
| `GET /api/admin/me/` | 401 if anonymous, 403 if authenticated but not staff. Returns user summary, `capabilities`, and `navCounts` (`pendingReviews`, `lowStock`) |

Client flow: fetch CSRF via existing `GET /api/csrf/` (also re-fetch after login/logout because Django rotates the token), send `X-CSRFToken` on every mutating request and `credentials: 'include'`. No JWT/token storage. Existing storefront sessions carry over because it is the same session cookie; signing in on the storefront as staff does not automatically grant anything until `/api/admin/me/` confirms staff status.

### 4.3 API surface

All responses JSON. IDs: Book/User/Publisher are UUIDs; Order/Review/Author/Category/ReviewHelpfulVote are integers.

| Area | Endpoint(s) | Notes / permissions |
| --- | --- | --- |
| Auth | `POST /api/admin/auth/login/`, `POST /api/admin/auth/logout/`, `GET /api/admin/me/` | See §4.2 |
| Dashboard | `GET /api/admin/dashboard/` | Wraps `get_dashboard_context(user)` + `get_nav_counts()`; serializer emits `null` for `grossRevenue`, `userCount` and trend revenue for non-superusers (`showRevenue: false`) |
| Books list | `GET /api/admin/books/?search=&status=&format=&language=&subscription_eligible=&stock_level=all_low\|out\|low\|in&price_state=missing\|priced&sort=&page=&page_size=` | `catalog.view_book`. Paginated `{count, page, pageSize, results[]}`. Mirrors `LowStockFilter`/`MissingPriceFilter` boundaries (`≤5`), `distinct()` on M2M search, `select_related`/`prefetch_related`, allowlisted sort keys |
| Book detail | `GET /api/admin/books/<uuid>/` | Full record + option lists (statuses, formats, languages, authors, categories, publishers) + `readOnlyFields` for this user |
| Book create/update/delete | `POST /api/admin/books/`, `PATCH /api/admin/books/<uuid>/`, `DELETE /api/admin/books/<uuid>/` | add/change/delete perms. Create auto-derives slug when blank (model `save()` does this); PATCH rejects `slug` and, for non-superusers, import-managed fields with 403; DELETE requires `catalog.delete_book` |
| Book bulk | `POST /api/admin/books/bulk/` body `{action, ids[], value?}` and `GET /api/admin/books/bulk-preview/?ids=...` | `catalog.change_book`. Actions: `publish`, `unpublish`, `block`, `draft`, `set_stock`, `restock`, `set_price`. Validates non-negative numbers; returns `{updated, warnings}` (publish warnings); writes one `LogEntry` via `log_bulk_action`. Preview returns up to 25 titles + total for the confirmation modal |
| Taxonomy | `GET/POST /api/admin/authors/`, `GET/PATCH/DELETE /api/admin/authors/<int:id>/`; same for `categories` and `publishers` | `catalog.view_/add_/change_/delete_<model>`. Search on name/email/website; Category slug required/unique, parent optional; list includes parent name/book count |
| Orders list | `GET /api/admin/orders/?search=&status=&payment_method=&created_after=&created_before=&page=&page_size=&sort=` | `orders.view_order`. Search id/email/names/street/city/phone; `itemCount` via annotated count; newest first |
| Order detail | `GET /api/admin/orders/<int:id>/` | Full order + items (`book {id,title,slug}` or null, quantity, unitPrice) + `allowedTransitions` computed from `ALLOWED_TRANSITIONS`. Customer/address/amounts/timestamps read-only |
| Order transitions | `POST /api/admin/orders/<int:id>/transition/` body `{status, reason?}`; `POST /api/admin/orders/bulk-transition/` body `{ids[], status, reason?}` | `orders.change_order`. Calls `transition_order(...)`; `InvalidOrderTransition` → 409/400 with message; response includes updated order + any restock warnings. Bulk loops per order and returns per-id `{id, ok, error?}` so partial success is reported like the current admin actions. Cancel default reason: "Cancelled from admin; stock restored." |
| Order delete | `DELETE /api/admin/orders/<int:id>/` | Superuser only |
| Reviews list | `GET /api/admin/reviews/?search=&status=&verified_purchase=&rating=&created_after=&sort=&page=&page_size=` | `reviews.view_review`. Pending-first default ordering (`pending → published → rejected`, then `-created_at`) unless explicit sort is supplied; includes helpful count, moderation reason, book title, reviewer username |
| Review detail / edit | `GET /api/admin/reviews/<int:id>/`; `PATCH /api/admin/reviews/<int:id>/`; `POST /api/admin/reviews/<int:id>/moderate/`; `POST /api/admin/reviews/bulk/` | `reviews.change_review`. Moderation (`publish`/`pending`/`reject`) goes through `moderate_reviews` (audited, stamps `updated_at`). Content edits restricted to rating/title/body; `verified_purchase`, `moderation_reason`, timestamps and helpful votes read-only. Single review includes helpful votes (`user`, `created_at`) |
| Review delete | `DELETE /api/admin/reviews/<int:id>/` | Superuser only |
| Helpful votes | `GET /api/admin/helpful-votes/?review=&user=&page=` | `reviews.view_reviewhelpfulvote`, read-only list |
| Users (superuser) | `GET /api/admin/users/?search=&is_staff=&is_active=&page=`; `GET/PATCH /api/admin/users/<uuid>/` | **`is_superuser` only.** Edit limited fields (`username`? no — keep read-only; `email`, `first_name`, `last_name`, `is_active`, `is_staff`, `groups`). No self-demotion lockout: refuse removing `is_staff`/`is_superuser` from yourself or the last superuser |
| Addresses (superuser) | `GET/POST /api/admin/addresses/`, `GET/PATCH/DELETE /api/admin/addresses/<uuid>/` | **`is_superuser` only** |
| SPA shell | `GET /admin/*` | `apps/api/templates/admin_spa.html` + manifest loader; no-cache on the HTML |

**Error convention:** `{ "error": "Human-readable message", "fields": {"price": ["…"]} }` with 400 validation, 401 unauthenticated, 403 forbidden/non-staff, 404, 405, 409 illegal state transition or conflict. Add `errorCode` only where the client must branch (e.g. `"not_staff"`, `"invalid_transition"`). Never include stack traces or customer card data (none is stored).

**Pagination:** default `page_size=25`, max `100`; response `{count, page, pageSize, results}`; parse/validate `sort` against an allowlist per resource (e.g. `-updated_at`, `title`, `price`, `stock`, `status`, `-created_at`).

### 4.4 Permission matrix (server-enforced)

| Capability | Superuser | Catalog & Orders Staff | Moderators | Other `is_staff` |
| --- | --- | --- | --- | --- |
| Dashboard (no revenue/user count) | ✓ | ✓ | ✓ | per perms |
| Dashboard revenue + user count | ✓ | — | — | — |
| Books view/change + bulk actions | ✓ | ✓ | — | per `catalog.*` perms |
| Books add/delete | ✓ | — | — | per `catalog.*` perms |
| Book import fields (`meta_data`, `drm_protected`, `subscription_eligible`) | ✓ | — (403 if sent) | — | superuser only |
| Authors/Categories/Publishers view/change | ✓ | ✓ | — | per perms |
| Authors/Categories/Publishers add/delete | ✓ | — | — | per perms |
| Orders view/change/transition (incl. order customer address) | ✓ | ✓ | — | per `orders.*` perms |
| Orders delete | ✓ | — | — | superuser only |
| Reviews view + moderation actions | ✓ | ✓ | ✓ | per `reviews.*` perms |
| Reviews delete | ✓ | — | — | superuser only |
| Users / Addresses | ✓ | — | — | superuser only (even with granted perms) |

Every endpoint re-checks these; `/me/` capabilities only drive rendering.

---

## 5. Frontend plan (`apps/admin`)

### 5.1 Project structure

```
apps/admin/
  index.html
  package.json                 # react, react-dom, react-router-dom, lucide-react; vite/tailwind devDeps
  vite.config.js               # port 5175, base '/admin/' dev / '/static/admin-app/' build, proxies, manifest
  tailwind.config.js           # Ketaby palette + fonts
  src/
    main.jsx
    App.jsx                    # BrowserRouter basename="/admin" + routes
    index.css
    lib/
      api.js                   # fetch wrapper: CSRF, JSON, error normalization, 401/403 hooks
      format.js                # currency, dates, status labels/colors, stock levels
    context/
      AuthContext.jsx          # /me/ bootstrap, login/logout, capabilities, navCounts, refresh()
      ToastContext.jsx         # success / warning / error stack
    components/
      AdminShell.jsx           # sidebar (Dashboard, Books, Authors, Categories, Publishers,
                               #   Orders, Reviews, Users*, "View storefront"), topbar, badges, mobile drawer
      RequireAuth.jsx          # wraps protected routes, renders LoginPage / 403 / loading
      RequireCapability.jsx    # route-level capability guard (renders ForbiddenPanel)
      DataTable.jsx            # sortable columns, selection, loading/empty/error states
      Pagination.jsx
      FilterBar.jsx / SearchInput.jsx
      ConfirmDialog.jsx        # accessible modal (focus trap, Esc, labelled buttons)
      StatusPill.jsx / StockBadge.jsx / BookThumb.jsx
      FormField.jsx, FormSection.jsx, MultiSelect.jsx (M2M authors/categories), Toast.jsx
      OrdersTrendChart.jsx     # 7-day SVG/CSS bars
    pages/
      LoginPage.jsx
      DashboardPage.jsx
      catalog/BooksListPage.jsx
      catalog/BookEditPage.jsx   # create + edit
      catalog/BulkConfirmDialog.jsx
      catalog/AuthorsPage.jsx / CategoriesPage.jsx / PublishersPage.jsx (shared TaxonomyPage)
      orders/OrdersListPage.jsx
      orders/OrderDetailPage.jsx
      reviews/ReviewsListPage.jsx
      reviews/ReviewDetailPage.jsx
      accounts/UsersPage.jsx / UserDetailPage.jsx      # superuser only
      accounts/AddressesPage.jsx / AddressDetailPage.jsx
      HelpfulVotesPage.jsx
      ForbiddenPage.jsx, NotFoundPage.jsx
    test/                      # Vitest + Testing Library (api client, guards, confirm dialog)
```

### 5.2 Routes and guards

| Route | Screen |
| --- | --- |
| `/admin/login` | Staff login form (email/username + password) |
| `/admin` | Dashboard |
| `/admin/books`, `/admin/books/new`, `/admin/books/:id` | Book list, create, edit |
| `/admin/authors`, `/admin/categories`, `/admin/publishers` | Taxonomy lists (inline create/edit modal or drawer) |
| `/admin/orders`, `/admin/orders/:id` | Order list + detail/fulfillment |
| `/admin/reviews`, `/admin/reviews/:id` | Moderation queue + detail |
| `/admin/helpful-votes` | Read-only helpful-vote list |
| `/admin/users`, `/admin/users/:id` | Users (superuser only) |
| `/admin/addresses`, `/admin/addresses/:id` | Addresses (superuser only) |
| `*` | Not found |

- `AuthProvider` calls `/api/admin/me/` on boot: anonymous → `/admin/login?next=…` (validate `next` is an internal `/admin/...` path); authenticated non-staff → explicit "not authorized" screen with sign-out; staff → app shell. Any API 401 flips to the login screen; 403 leaves the current page and shows the server message.
- URL query params are the source of truth for list filters/search/sort/page (`useSearchParams`), so refresh, browser back/forward, and dashboard queue links (e.g. `/admin/reviews?status=pending`, `/admin/books?stock_level=all_low`) work exactly like Django changelist query links today.
- On successful login, navigate to validated `next` or `/admin`; refresh capabilities/nav counts; after any mutation call `refreshNavCounts()` so badges stay current.

### 5.3 Screen behaviours

- **Dashboard:** KPI cards (hide revenue + user count unless `capabilities.dashboard.revenue`), 7-day order/revenue bars with accessible labels, three queue panels linking to filtered lists/order details, "Manage" quick links respecting capabilities. Loading skeletons and retry on error.
- **Books list:** debounced search (300 ms) across title/isbn/slug/author/publisher; filter dropdowns mirroring the six Django filters; sortable headers; thumbnail, stock badge (`ok`/`low`/`out`), status pill, categories; row checkboxes with select-all-on-page; bulk action bar appears on selection.
  - Status bulk actions apply directly after a lightweight confirmation (or immediately for unpublish/draft) and surface warnings returned by the server.
  - Value actions (`Set stock to`, `Restock by`, `Set price`) open the confirmation dialog: shows affected titles/count from selected rows + `bulk-preview`, numeric input (`min=0`, `step=1` or `0.01`), server-side validation errors, then refresh list + nav counts.
  - "New book" and Delete shown only with `books.add` / `books.delete`.
- **Book create/edit:** sections Basics (title, isbn, description, authors, publisher, language, categories), Publication (status, format, edition, publication date, cover URL), Pricing & inventory (price, stock, page count), Import-managed (visible only to superusers; omitted/disabled for others). Slug auto-fills from title on create and locks after first save (read-only on edit). Show server field errors inline, dirty-state prompt before leaving, success toast, publish warning surfaced after save.
- **Orders list/detail:** status filters, search, date-range filter (replacing date hierarchy), item count, totals. Detail shows read-only customer, address, items, amounts, timestamps; status controls render only actions in `allowedTransitions` (`Mark placed`, `Mark fulfilled`, `Cancel & restock`), with explicit confirmation for cancel stating stock will be restored. Response warnings (skipped line items) shown as warning toasts. Bulk transitions on the list report succeeded/failed rows (illegal transitions are not silently dropped). Delete only for superusers.
- **Reviews list/detail:** default pending-first view with status tabs/badges; filters for verified purchase, rating, date; helpful count, moderation note; actions Publish / Move to pending / Reject (single + bulk) through the moderation endpoints; superuser delete; helpful votes list in detail. Content edit fields only if `reviews.change` and the open decision keeps them.
- **Taxonomy pages:** searchable list, create/edit drawer or modal with validation, delete gated by delete capability and confirmed with dependency warning (books keep existing relations / cascade per model).
- **Users/Addresses:** superuser-only routes; search, detail, safe edits (activate/deactivate, staff/superuser flags, group assignment, contact fields); guard against self-lockout. Addresses CRUD.
- **UX baseline:** inline loading/empty/error states with retry, buttons disabled while submitting, toast stack, keyboard-accessible modals/forms, horizontal-scroll tables on narrow screens, sidebar collapses to a drawer. Storefront link opens in a new tab with `rel="noopener"`.

### 5.4 API client and state

- `lib/api.js`: wrapper around `fetch` with `credentials: 'include'`; lazily fetches `/api/csrf/`, sends `X-CSRFToken` on POST/PATCH/DELETE, refreshes token + retries once on CSRF 403, invalidates token after login/logout; normalizes errors into `{status, message, fields}`; emits auth events for 401.
- A small `useApi(fetcher, deps)` hook with `AbortController`, `{data, loading, error, reload}`; mutations call the endpoint, then `reload()` the list/detail and nav counts. No global cache library — screens are low-cardinality and correctness after writes matters more.
- Client-side capability helpers read `AuthContext`; every action button has a corresponding server check in tests (UI gating is UX only).
- `lib/format.js`: `Intl.NumberFormat` currency, date formatting in UTC like the server (`TIME_ZONE = 'UTC'`), status/stock label helpers shared across screens.

---

## 6. Security and data-integrity checklist

- Every `/api/admin/*` endpoint (except login) requires authenticated, active, `is_staff`; every action re-checks Django model perms via `admin_policy`; accounts endpoints hard-check `is_superuser`. Tests must prove non-staff and under-privileged staff get 401/403.
- CSRF enforced on all admin writes (no `csrf_exempt`); session cookie same-origin (`credentials: 'include'`), no auth tokens in web storage; fetch new CSRF token after login/logout.
- Reuse `transition_order`, `set_stock`/`restock`/`set_price`/`set_status`, `moderate_reviews` — never reimplement stock math or transition rules in views/React. All stock mutations stay inside `transaction.atomic()` with `F()`; cancellation stays serialized with `select_for_update()` and restores stock exactly once. Invalid/target-same transitions return 409 and do not touch stock.
- Immutability: `OrderItem.unit_price/quantity`, order amounts/customer/address/timestamps are read-only in API and UI; only `Order.status` changes via the service. `Review.verified_purchase`, `moderation_reason`, timestamps, helpful votes are read-only. `Book.slug` is read-only on edit; `meta_data`, `drm_protected`, `subscription_eligible` are superuser-only (reject payloads containing them from others with 403).
- Deletions: Order and Review delete are superuser-only regardless of perms; User/Address management is superuser-only; no bulk delete endpoints.
- PII: order detail exposes customer/address only to users with `orders.view_order` (ops staff need it); Users/Addresses never exposed to non-superusers. Never log customer card data (none is stored) or full review/user payloads.
- Audit: preserve `LogEntry` writes for bulk book actions, review moderation, and order transitions with actor, count, and reason. New API tests assert the log entries.
- Queries: server-side pagination + page-size cap, sort/filter allowlists, `select_related`/`prefetch_related`, `distinct()` for M2M search, no unbounded list endpoints.
- Login hardening: reject non-staff before establishing a lasting session; (recommended) simple cache-based throttle on failed admin logins. Production continues to rely on HTTPS + `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE`/HSTS noted in the earlier plan.
- React safety: render review/description text as text (never `dangerouslySetInnerHTML`); no secrets in the SPA bundle; admin build output git-ignored and collected only at deploy.

---

## 7. Testing and QA

**Django tests (new `apps/api/apps/admin_api/tests/` + keep service tests):**
- Auth: staff login succeeds, non-staff login returns 403 with no session, inactive staff rejected, logout works; `/me/` 401 anonymous / 403 non-staff / capabilities + nav counts for each group; CSRF enforced (`Client(enforce_csrf_checks=True)`: mutations without token 403, with token 200).
- Permissions: full matrix from §4.4 — Catalog & Orders Staff, Moderators, view-only staff, superuser. Non-superuser PATCH with `meta_data`/`drm_protected`/`subscription_eligible` or `slug` → 403; accounts endpoints 403 for staff even with accounts perms; order/review delete 403 for non-superuser; revenue/user count null for staff.
- Dashboard JSON matches `get_dashboard_context` (cancelled excluded from revenue, 7 buckets, queues).
- Catalog: low-stock boundaries (0/5/6), missing-price, deduped author/publisher search, pagination + sort allowlist; bulk set stock/restock/set price atomic and reject negatives; publish returns warnings for missing price/zero stock; `LogEntry` written; create/edit validation; taxonomy CRUD perms.
- Orders: list/detail shapes and `allowedTransitions`; placed→fulfilled, pending→placed; cancel restores stock exactly once (repeat cancel → 409, stock unchanged); illegal transitions rejected; fulfilled→cancel rejected; deleted-book line yields warning; bulk partial results; audit entry actor/reason; delete superuser-only.
- Reviews: pending-first default ordering, explicit sort override, filters/search; moderation updates `updated_at` + status + `LogEntry`; rating aggregates reflect moderation (existing GraphQL test pattern); delete superuser-only; helpful votes list read-only.
- Keep existing service/GraphQL/accounts tests green; legacy admin tests remain while `/django-admin/` fallback exists (update URL/path assumptions in `apps/core/tests.py`).

**Frontend tests (Vitest + React Testing Library, dev-only deps):**
- `lib/api.js`: CSRF header, 403 token refresh/retry, 401 callback, error normalization.
- `RequireAuth` / `RequireCapability`: anonymous redirect to login, non-staff block, capability-hidden nav/actions.
- Bulk confirm dialog: numeric validation, payload shape, warning display.
- Order detail: only `allowedTransitions` actions rendered; cancel confirmation.
- URL param filters serialize/deserialize for lists.

**Commands:**
```bash
cd apps/api
python manage.py check
python manage.py test apps.admin_api apps.orders apps.catalog apps.reviews apps.core apps.accounts

cd apps/admin
npm install
npm run test
npm run build

# root convenience
npm run build:admin
```

**Manual QA checklist:**
1. Dev: run API `:8000` + admin `:5175`; sign in as superuser, as Catalog & Orders Staff, as Moderator; verify nav/badges/actions and direct-URL forbidden pages.
2. Place an order from the storefront (`FOLIO10`), cancel it in the new admin, confirm stock is restored and order is read-only; re-cancel is rejected.
3. Publish/unpublish a book and verify `/graphql/` `books` + storefront visibility; publish an unpriced/out-of-stock book and confirm warning; verify non-superuser cannot edit import fields/slug.
4. Report a review from the storefront → appears first in queue → publish/reject → rating summary updates.
5. Refresh on deep links (`/admin/books/<id>`, `/admin/orders?status=placed`) in the production build; verify manifest asset loading via `collectstatic` with `DEBUG=False`.
6. Rollback toggle: `REACT_ADMIN_ENABLED=0` restores old `/admin/`; legacy `/django-admin/` works during transition.
7. Keyboard navigation, modal focus trap, empty/error states, mobile layout.

---

## 8. Implementation order

| Phase | Deliverable | Exit criteria |
| --- | --- | --- |
| **0 — Policy + staff API foundation** | `admin_policy.py`; service warning refactor; `admin_api` app with auth (`login`/`logout`/`me`), dashboard, permissions framework, `/api/admin/` routing; Django admin temporarily still at `/admin/` | Auth/CSRF/permission/dashboard API tests pass; no changes to storefront schema |
| **1 — React scaffold + read-only parity** | `apps/admin` Vite/React/Router/Tailwind app, login, shell/nav with badges, Dashboard, Books list/detail (read-only), Orders list/detail, Reviews list/detail, taxonomy lists, Helpful votes list, URL-synced filters/pagination; dev server `:5175` | A staff member can sign in and inspect every current admin list/detail through React; capability guards verified; frontend tests + build pass |
| **2 — Catalog writes** | Book create/edit forms with field policy + validation, bulk status/value actions with confirmation dialog + preview + warnings, taxonomy CRUD, nav/dashboard refresh after writes | Bulk stock/price/restock/publish flows match Django admin outcomes and `LogEntry` audit; restricted-field 403s enforced and tested |
| **3 — Order + review writes** | Order single/bulk transitions with allowed-action buttons and cancel confirmation/warnings, review single/bulk moderation, superuser deletes | Stock-restoration invariant proven end-to-end via API tests and manual QA; moderation updates storefront aggregates |
| **4 — Superuser tools** | Users list/detail/safe edits, Addresses CRUD, Review deletion, delete guards/self-lockout protection | Superuser-only gates proven; parity checklist for every current admin screen complete |
| **5 — Cutover and cleanup** | Build → `apps/api/app/static/admin-app/`, manifest SPA view/template, URL switch with `REACT_ADMIN_ENABLED`, rollback config, README + docs updates, legacy `/django-admin/` (superuser-only) fallback, then remove custom legacy templates/CSS and obsolete admin UI tests after sign-off; keep `LogEntry` app/services | Production build served at `/admin/`, full backend + frontend test suites pass, manual QA checklist signed off, release notes include rollback flag |

Rough sizing: Phase 0 S/M, Phase 1 M/L, Phase 2 M/L, Phase 3 M, Phase 4 S/M, Phase 5 S/M. No schema migrations at any phase.

---

## 9. File-by-file change map

**Backend (`apps/api`)**
- New: `apps/admin_api/` (`apps.py`, `urls.py`, `decorators.py`, `views/{auth,dashboard,catalog,orders,reviews,accounts,taxonomy}.py`, `serializers.py`, `tests/`).
- New: `apps/core/admin_policy.py`, `templates/admin_spa.html`, SPA view (e.g. `apps/core/admin_spa.py` or in `admin_api`).
- Edit: `apps/catalog/services/inventory.py` (warning helper + bulk dispatcher), `apps/catalog/admin.py` (reuse helper); `apps/orders/services.py` (structured warnings; keep `request` log), `apps/orders/admin.py` (reuse); `apps/reviews/services.py` (optional content-update helper); `apps/accounts/admin.py` (use `admin_policy`); `config/urls.py`, `config/settings/base.py` (include `/api/admin/`, CORS/CSRF port 5175 defaults, `REACT_ADMIN_ENABLED`, SPA catch-all); `apps/core/tests.py` (path assertion).
- Update docs: `README.md` (admin section, dev/build commands, URL/env flag), `docs/admin-panel-build-plan.md` (note superseded UI direction), this file status when implemented.
- Remove after Phase 5 sign-off: `apps/api/templates/admin/*` overrides, `apps/api/app/static/admin/css/ketaby_admin.css`, legacy `KetabyAdminSite` template/dashboard UI tests (keep `admin_dashboard.py` query helpers used by API; keep `django.contrib.admin` for `LogEntry`).

**Frontend**
- New: `apps/admin/` complete Vite project (package.json, lockfile, vite/tailwind/postcss configs, index.html, `src/` as in §5.1, tests).
- Edit: root `package.json` (`dev:admin`, `build:admin`, `test:admin` scripts), `.gitignore` (built `apps/api/app/static/admin-app/`, `apps/admin/node_modules`, `dist`), `apps/web/vite.config.js` (proxy notes for `/admin` and `/django-admin` after cutover).

---

## 10. Risks, rollback, and open decisions

**Risks and mitigations**
- **Policy drift between REST API and legacy Django admin** → single `admin_policy.py` + service layer, shared tests; legacy admin delegates to same helpers.
- **Session/CSRF breakage across dev proxy** → follow the existing `apps/web` proxy pattern (`changeOrigin: false`), add 5175 to trusted origins, test with `enforce_csrf_checks=True`, refresh token after login.
- **Stock-restoration regressions** → API calls existing services only; dedicated atomic/idempotency tests mirroring current `OrderAdminTests`.
- **Cutover breaks bookmarked `/admin/` links** → SPA `/admin/...` routes mirror common Django changelist query params; temporary `/django-admin/` fallback + `REACT_ADMIN_ENABLED` rollback.
- **Build/deploy mistakes (missing manifest, stale hashed assets)** → manifest-driven template, `collectstatic` + `DEBUG=False` check in QA, fixed dev/build base paths.

**Rollback:** set `REACT_ADMIN_ENABLED=0` to route `/admin/` back to Django admin; flip back without data changes (no migrations). Keep `/django-admin/` reachable to superusers during the transition.

**Open decisions to confirm before Phase 2/4**
1. **User management depth:** recommended scope is list/search/detail + activate/deactivate, staff/superuser flags, group assignment, contact fields; password creation/reset stays in Django admin/`changepassword` initially. Confirm whether full `UserAdmin` add/change parity is required.
2. **Review content editing:** recommended to keep React moderation-only (publish/pending/reject + delete); editing rating/title/body stays available only if staff need it (currently possible in Django admin change form).
3. **Legacy `/django-admin/` lifetime:** recommended keep as superuser-only break-glass for one release, then disable the route while keeping `django.contrib.admin` for `LogEntry`.
4. **Frontend language:** plan assumes JS/JSX to match `apps/web`; TypeScript would add config/tooling for both new files and tests.
5. **Dashboard revenue granularity for staff:** current rule hides all revenue from non-superusers; preserved as-is unless product wants a staff-visible operational total.
