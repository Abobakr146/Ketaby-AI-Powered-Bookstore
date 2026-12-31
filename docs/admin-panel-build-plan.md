# Admin Panel Build Plan — Enhancing Django Admin

> **UI update:** The admin UI has been rebuilt in React at `/admin/` (`apps/admin`) backed by `/api/admin/`; see `docs/admin-react-rebuild-plan.md`. Django admin remains at `/django-admin/` as a transitional fallback (`REACT_ADMIN_ENABLED=0` restores the old routing). The rules, permissions, and invariants in this document remain the server-side source of truth.

**Decision:** Enhance the existing Django admin at `/admin/` (no new React admin app, no third-party admin skins).
**Phase 1 scope:** Core operations — dashboard KPIs, catalog + stock/price editing, order status/fulfillment, review moderation.
**Status:** Phase 1 implemented (steps 1–6). `python manage.py test` passes (97 tests).
Policy decisions in §8 remain open; no model migrations were needed.

---

## 1. Current state (baseline)

`/admin/` is already live: `django.contrib.admin` is in `INSTALLED_APPS` (`apps/api/config/settings/base.py`), routed at `path('admin/', admin.site.urls)` (`apps/api/config/urls.py`), and proxied from the Vite dev server via `/admin`, `/static`, `/media` (`apps/web/vite.config.js`). `AUTH_USER_MODEL = 'accounts.User'` extends `AbstractUser`, so `is_staff`, `is_superuser`, `groups`, and `user_permissions` are already available.

| App | Currently in admin | Gaps relevant to Phase 1 |
| --- | --- | --- |
| `accounts` | `User` (basic `UserAdmin`), `Address` (bare register) | No staff role/group setup, no `UserBook` registration, no read-only PII guard for non-superusers |
| `catalog` | `Book` (list/filter/search, slug prepopulate), `Author`, `Category`, `Publisher` (bare) | No stock/price bulk actions, no low-stock filter, no status transition actions, no cover/meta_data visibility |
| `orders` | `Order` (inline items, read-only checkout snapshot, status editable), `OrderItem` inline | **Status can be set to `cancelled` without restoring `Book.stock`**; no transition rules, no fulfillment actions, no dashboard |
| `reviews` | `Review` (publish / pending / reject bulk actions), `ReviewHelpfulVote` | No pending-first queue view, no helpful-vote inline, no moderator audit trail |
| `core` | *nothing registered* | `JournalArticle`, `NewsletterSubscriber`, `Language` unregistered (deferred to Phase 2) |
| `cart`, `billing` | *nothing registered* | `Cart`/`CartItem` unregistered; `billing/models.py` is empty (deferred) |

Key implementation facts to build on:

- `createOrder` in `apps/api/apps/graphql/mutations.py` is the only stock writer today: it decrements `Book.stock` atomically with `Book.objects.filter(id=..., stock__gte=qty).update(stock=F("stock") - qty)` inside `transaction.atomic()`. Nothing restores stock when an order is cancelled.
- `Order.Status`: `pending`, `placed`, `fulfilled`, `cancelled` (default `placed`; `apps/api/apps/orders/models/order.py`). `OrderItem` snapshots `unit_price` and holds `book` with `on_delete=SET_NULL`.
- `Book.Status`: `draft`, `published`, `unpublished`, `blocked` (`apps/api/apps/catalog/enums.py`). Public catalog queries filter `status="published"`, so unpublishing/blocking immediately hides a book from the storefront. `Book.stock` is `PositiveIntegerField` with `MinValueValidator(0)`.
- `Review.status`: `pending`, `published`, `rejected`; public queries and rating aggregates only count `published`. `ReportReview` moves a published review to `pending`; `CreateReview` currently publishes immediately (policy note in §8).
- Custom templates directory: `apps/api/templates/` (`TEMPLATES[0]["DIRS"]` in `base.py`). Custom static directory: `apps/api/app/static/` (`STATICFILES_DIRS` in `base.py`). Neither exists yet.
- No admin-role bootstrap command; superusers exist only if created manually with `manage.py createsuperuser`.
- Requirements are intentionally lean (`requirements.txt` has no admin-pack dependency). This plan adds **zero new Python packages**.

---

## 2. Target capabilities for Phase 1

### 2.1 Dashboard (`/admin/` index)
Replace the default app-list landing page with an operations dashboard visible to `is_staff` users:
- **KPI cards:** published books, low/out-of-stock titles (`stock <= 5` and `stock == 0`), orders today / last 7 days, gross revenue from non-cancelled orders, pending/reported reviews, newsletter subscribers (count only; details in Phase 2).
- **Queues:** latest 10 orders (link to change view), reviews in `pending`, books with `stock <= 5`.
- **7-day order/revenue trend:** simple server-computed daily buckets rendered as a lightweight CSS/SVG bar chart — no chart library.
- **Permissions:** staff sees operational KPIs only; superuser also sees revenue totals and user count. All queries are aggregate/queryset-level and use `select_related`/`values` so the index stays under a handful of queries.

### 2.2 Catalog & inventory (`BookAdmin`)
- Richer list: `title`, `slug`, `status`, `format`, `price`, `stock`, `category_names`, `updated_at`, plus a colored stock indicator and small cover thumbnail (`cover_url` / `/api/b2/<slug>/cover/`).
- Filters: `status`, `format`, `language`, `subscription_eligible`, plus custom `LowStockFilter` (out of stock, <= 5, in stock) and `MissingPriceFilter`.
- Search: `title`, `isbn`, `slug`, `author__name`, `publisher__name` (use `list_select_related` and `distinct()` to avoid duplicate rows from M2M joins).
- Bulk actions: **Publish**, **Unpublish**, **Block**, **Mark draft**, **Set stock to N**, **Restock by N** (atomic `F("stock") + N`), **Set price** — with a confirmation page showing affected titles/counts for stock-mutating actions.
- Validation: block `stock < 0` and `price < 0` (model validators already exist); warn when setting `status=published` on a book with `price is None` or `stock == 0` (`messages.warning`, do not silently publish broken checkout rows).
- Read-only fields for non-superusers: `meta_data`, `drm_protected`, `subscription_eligible` (import-managed defaults) — editable by superuser only. `slug` stays prepopulated/read-only after creation to avoid breaking `/book/<slug>` links and B2 asset URLs keyed by slug.
- Register `Author`, `Category`, `Publisher` with `search_fields`, `list_display`, and slug prepopulation where applicable.

### 2.3 Order fulfillment & stock restoration (`OrderAdmin`)
- Extract order state logic into `apps/api/apps/orders/services.py` so admin and future API/worker code share one implementation:
  - `ALLOWED_TRANSITIONS = {pending: {placed, cancelled}, placed: {fulfilled, cancelled}, fulfilled: set(), cancelled: set()}`.
  - `transition_order(order, target_status, *, request=None)` decorated with `@transaction.atomic`: lock the row (`select_for_update()`), validate the transition, update status, and **when transitioning into `cancelled`, restore `Book.stock`** using `Book.objects.filter(id=item.book_id).update(stock=F("stock") + item.quantity)` for every `OrderItem` with a non-null `book`. Guard idempotency so concurrent cancel calls cannot double-restore (the lock + status check ensures only the actual transition restores). Emit an `admin.LogEntry` (via `log_change`) or an `AdminAuditLog` row (§4) with reason.
  - Guard against `OrderItem.book is None` (deleted book) — skip restock and record a warning message to the moderator.
- `OrderAdmin` changes:
  - Replace raw `status` editing with **fulfillment actions** on the changelist (`Mark placed`, `Mark fulfilled`, `Cancel & restock`) plus the change form's status field validated through `transition_order` in `save_model`.
  - `list_display` adds `item_count`, `created_at`; `list_filter` keeps `status`, `payment_method`, `created_at`; `date_hierarchy = "created_at"`; `list_select_related = ("user",)` and `prefetch_related("items__book")` to fix the N+1 in `item_count` (`super().get_queryset(request).prefetch_related("items")` currently prefetches items but `item_count` calls `obj.items.count()`, which hits the DB per row — use `len(obj.items.all())`).
  - Keep all checkout financial/customer/PII fields read-only and `OrderItemInline` read-only (`extra = 0`, no add/delete).
  - Superuser-only: `delete_order` (restrict deletion via `has_delete_permission` to superusers; cancelling is the normal path).
  - Optional Phase 1b: CSV export of filtered orders via Django admin's built-in `actions` (no dependency).

### 2.4 Review moderation (`ReviewAdmin`)
- Default changelist shows the **pending queue first** (custom `PendingFirstFilter` or ordered by `status` priority then `-created_at`), with `list_filter` including `created_at`, `rating`, `verified_purchase`, `status`.
- `list_select_related = ("book", "user")`; `readonly_fields` includes `created_at`, `updated_at`, `verified_purchase`, plus `helpful_vote_count` annotation. Add a read-only `ReviewHelpfulVoteInline` (`extra = 0`, no add/delete).
- Keep `publish_reviews`, `mark_pending`, `reject_reviews` bulk actions, but route them through a shared moderation service (`apps/api/apps/reviews/services.py`) that: validates target status, calls `queryset.update(status=..., updated_at=timezone.now())`, logs one `LogEntry`/audit record per action with the moderator and reason, and reports the affected count via `message_user`.
- Restrict status edits on the change form for staff without `reviews.change_review`; moderators with that permission can publish/reject, superusers can also delete.
- Public rating aggregates are annotated on `Book` from `status="published"` reviews (`apps/api/apps/graphql/catalog/resolvers.py`), so moderation changes take effect on the storefront immediately without cache invalidation.

### 2.5 Access control & audit
- `is_staff` is the single gate for `/admin/` — no custom login backend. Create a **"Catalog & Orders Staff"** Django group with view/change permissions on `catalog`, `orders`, `reviews` (explicitly excluding `delete_*`, `accounts`, and sensitive `Book` fields via `get_readonly_fields`), and a **"Moderators"** group with `reviews.view_review` / `reviews.change_review` plus `delete_review` withheld. Superusers keep full access.
- Add an audit trail: prefer using Django's built-in `django_admin_log` (`LogEntry`) for every custom bulk action and `transition_order` call (cheap, zero new tables). If per-row before/after snapshots of stock/price/status are needed, add a small `core.AdminAuditLog` model (`actor`, `action`, `content_type`, `object_id`, `payload JSONField`, `created_at`) with one migration — **recommended as Phase 1b** to avoid scope creep.
- Add a management command `apps/api/apps/core/management/commands/bootstrap_admin_groups.py` (idempotent) that creates the staff groups and assigns permissions, plus README documentation of `createsuperuser`.

### 2.6 Admin UI polish (no new dependencies)
- Custom `AdminSite` subclass in `apps/api/config/admin_site.py` (or `apps/api/apps/core/admin_site.py`), set as `admin.site` in `config/urls.py` or via `default_site` in an `AppConfig`:
  - `site_header = "Ketaby Administration"`, `site_title`, `index_title = "Operations"`, `index_template = "admin/index.html"`, `login_template = "admin/login.html"`.
  - Reorder `get_app_list` so Catalog, Orders, Reviews, Accounts appear first; mark Pending Reviews and Low Stock with quick counts.
- Templates in `apps/api/templates/admin/`: override `index.html` (dashboard KPIs/queues) and `base_site.html` (branding + link back to storefront). Keep Django's default admin nav and change forms intact — no forked templates of `change_form.html` unless needed.
- Static CSS in `apps/api/app/static/admin/css/ketaby_admin.css`, loaded from `base_site.html` via `{% static %}`. Match the storefront editorial palette already used in `apps/web` (cream `#F5F0E6`, ink `#26231D`, forest `#2F4A3C`, gold `#D8BD8A`) with accessible contrast; no JS needed.
- `STATIC_URL = 'static/'` and `STATICFILES_DIRS = [BASE_DIR / 'app' / 'static']` already exist, so `collectstatic` will pick this up without settings changes. Verify `django.contrib.staticfiles` finds `apps/api/app/static` before styling work starts.

---

## 3. File-by-file implementation order

| Step | Files | Deliverable |
| --- | --- | --- |
| 1 | `apps/api/apps/orders/services.py`, `apps/api/apps/orders/admin.py`, `apps/api/apps/orders/tests.py` | `transition_order` + stock restoration + fulfillment actions; **highest priority bug fix** |
| 2 | `apps/api/apps/catalog/admin.py`, `apps/api/apps/catalog/services.py` (stock/price bulk ops), `apps/api/apps/catalog/tests.py` | Inventory filters, bulk actions, validation |
| 3 | `apps/api/apps/reviews/services.py`, `apps/api/apps/reviews/admin.py`, `apps/api/apps/reviews/tests.py` | Pending queue, audited moderation actions, helpful-vote inline |
| 4 | `apps/api/apps/core/admin_dashboard.py` (query helpers), `apps/api/apps/core/admin_site.py`, `apps/api/templates/admin/index.html`, `apps/api/templates/admin/base_site.html`, `apps/api/app/static/admin/css/ketaby_admin.css` | Dashboard + branding |
| 5 | `apps/api/apps/accounts/admin.py`, `apps/api/apps/core/management/commands/bootstrap_admin_groups.py` | Staff roles, PII guards, group bootstrap command |
| 6 | `apps/api/apps/core/admin_config.py`, `apps/api/config/settings/base.py`, `README.md`, `docs/admin-panel-build-plan.md` | Wire custom site via `KetabyAdminConfig` (keeps `admin.site`/`urls.py` unchanged), set `STATIC_ROOT`, document admin workflow and bootstrap |

No model schema changes are required for Phase 1 if audit logging uses `django_admin_log`. Any `AdminAuditLog` model in Phase 1b needs one migration via `python manage.py makemigrations`.

---

## 4. Security and data-integrity checklist

- **Authentication:** Django's existing session auth + CSRF; Vite proxies `/admin`, `/static`, `/media` to `127.0.0.1:8000` (`apps/web/vite.config.js`). In production, serve `/admin/` behind HTTPS with `ALLOWED_HOSTS`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, and `SECURE_HSTS_SECONDS` set in `config/settings/prod.py` (currently only `DEBUG = False` and `ALLOWED_HOSTS` are set).
- **Authorization:** `/admin/` requires `is_staff`; every custom admin action must call `self.has_change_permission(request)` / `self.has_delete_permission(request)` explicitly (Django does not auto-guard custom actions). `graphql/` mutations are unaffected by admin changes; do **not** add staff fields to the public GraphQL schema for Phase 1.
- **Inventory integrity:** all stock mutations use `F()` expressions inside `transaction.atomic()` (never read-modify-write on a Python integer), and `Order.Status` transitions are serialized with `select_for_update()`. Restock only on a real `placed`/`pending` → `cancelled` transition.
- **PII:** order/customer/address fields remain read-only in admin; staff group cannot view `accounts.User` or edit `Order` financial snapshots.
- **Immutability:** never allow editing `OrderItem.unit_price`, `quantity`, `Order.subtotal/discount_total/tax_total/total_price`, or `created_at` — these are checkout history.
- **Deletions:** restrict `Order.delete` and `Review.delete` to superusers; use status changes instead.
- **Audit:** log actor, target, action, and affected count for every bulk action and status transition; never log customer card data (card inputs are display-only and never sent to the server).

---

## 5. Testing and verification

**New tests (Django `TestCase` + `django.test.Client`):**
- `apps/api/apps/orders/tests.py`: cancelling a `placed` order restores exact `Book.stock` once; repeated/re-entrant cancel does not double-restore; `fulfilled` cannot be cancelled; `pending → fulfilled` rejected; restock skips `OrderItem` with `book=None`; admin `Cancel & restock` action requires `change_order` permission; stock decrement from `createOrder` + admin cancel returns stock to original value (end-to-end invariant).
- `apps/api/apps/catalog/tests.py`: `Restock by N` / `Set stock to N` bulk actions apply atomically and stay >= 0; `Publish` warns on `price=None` or `stock=0`; non-superuser cannot edit `meta_data`; low-stock filter boundaries (0, 5, 6).
- `apps/api/apps/reviews/tests.py`: publish/pending/reject actions update status + `updated_at`; rating aggregates on `Book` reflect moderation status; moderator without `change_review` gets 403/redirect on custom actions.
- `apps/api/apps/core/tests.py`: dashboard KPI/trend helpers return correct counts and exclude cancelled orders from revenue; custom `AdminSite` index renders for staff and denies anonymous users.

**Run:**
```bash
cd apps/api
python manage.py check
python manage.py makemigrations --check --dry-run   # after any Phase 1b migration
python manage.py test apps.orders apps.catalog apps.reviews apps.core apps.accounts
```

**Manual QA checklist:**
1. `python manage.py createsuperuser` → sign in at `http://localhost:5174/admin/` (via Vite proxy) and at `http://127.0.0.1:8000/admin/`.
2. Place an order from the storefront (`FOLIO10` promo), confirm `Book.stock` drops, cancel it in admin, confirm stock returns and the order is read-only.
3. Publish/unpublish a book and verify it disappears from `/graphql/` `books` and the storefront.
4. Report a review from the storefront, confirm it enters the admin pending queue, publish it, confirm rating summary updates.
5. Sign in as a group-restricted staff user and verify forbidden models/fields/actions are unavailable.
6. `python manage.py collectstatic --noinput` and load `/admin/` with `DEBUG=False` to verify CSS/templates render.

**Documentation:** update `README.md` API surface section with the dashboard, staff group bootstrap command (`python manage.py bootstrap_admin_groups`), and the order-cancellation restock behavior.

---

## 6. Phasing and deferred work

- **Phase 1 (implemented):** steps 1–6 above — dashboard, catalog/inventory, order fulfillment + stock restoration, review moderation, staff roles, branding. Audit logging uses `django_admin_log`; `AdminAuditLog` is still deferred.
- **Phase 1b (small follow-ups):** `AdminAuditLog` model + migration for before/after snapshots, order CSV export, email/notification hook on cancellation.
- **Phase 2 (content & users, out of scope here):** register `JournalArticle`, `NewsletterSubscriber`, `Language`, `UserBook`, `Address`; editor workflow for the journal; user search/deactivation.
- **Phase 3 (platform admin, out of scope here):** `Cart`/`CartItem` views, billing/payment administration, refund workflows, reporting/analytics exports, and only then consider a custom React admin UI backed by a staff-only GraphQL API.

### Policy decisions to confirm before step 3
1. **Review publication default:** today new reviews publish immediately and become `pending` only when reported; `docs/digital-bookstore-guide.md` specifies `pending` on creation with staff approval. Switching to pending-on-create requires changing `CreateReview` in `apps/api/apps/graphql/mutations.py` and the storefront copy in `apps/web/src/components/ReviewModal.jsx`. Phase 1 assumes the current behavior stays.
2. **Restock on `fulfilled → cancelled`:** plan blocks it (requires a refund workflow, Phase 3). Confirm if staff need an override with an explicit reason.
3. **Manual stock edits:** `Set stock to N` can oversell if stock is below outstanding placed orders; plan warns but allows it. Confirm whether a hard floor of `sum(placed order quantities)` should be enforced.
