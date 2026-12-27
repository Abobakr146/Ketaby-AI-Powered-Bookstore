# PDF Reader Build Plan — Protected In-Browser Reading

**Decision:** Build a full-screen, in-browser PDF reader in `apps/web` using PDF.js, backed by authenticated byte-range delivery from Django and private Backblaze B2 storage. Reader access comes from a small `library` entitlement slice, and reading progress is stored per asset version in a new `reading` app.

**Status:** Implemented (Phases 1–3 and the Phase 4 reading features: outline, bookmarks, text search, continue-reading shelf, order read buttons, and the **My library** page backed by `myLibrary`). Deferred: owner-only download endpoint, thumbnails, highlights, EPUB, subscriptions, offline/PWA, and file encryption/DRM.

**Implementation notes / deliberate adjustments**
- `PDF_READER_ENABLED` defaults to on (`1`) after launch; set it to `0` to hide/disable reader APIs and UI. Disabling never reopens anonymous PDF delivery.
- Books up to 10 MB are fetched in one authenticated request and rendered from memory (one B2 round-trip is much faster than dozens of sequential ranges through the origin). Larger PDFs use the authenticated range transport with 512 KiB chunks. Every fetch still goes through `GET /api/reader/assets/<assetId>/content/` with per-request access checks and ticket refresh.
- `B2Client` now caches B2 account authorization and download tokens across instances so range requests do not re-authorize on every call.
- Entitlements were implemented as a thin `library` slice over the existing `User`/`Order` model (the guide's `Customer`, channels, and subscriptions remain deferred). The import command also registers assets for newly created books.
- Reader ticket TTL is 15 minutes, capped at `entitlement.expires_at`; the frontend refreshes proactively and on 401 without reopening the document when using the range transport.

**Relation to existing docs:** This implements the PDF portion of `docs/digital-bookstore-guide.md` (§ *Authorize reading and downloads*, § *Store reading activity*, `readerSession`, `readingProgressSet`) on the current Django `User` / `Order` / `Book` model. Subscriptions, channels, billing/refunds, EPUB, highlights, and the `Customer` identity model are deferred.

**Recommended launch scope:** Signed-in owners of a PDF can open it in the reader, navigate, zoom, and resume where they left off. Anonymous users and non-owners cannot fetch PDF bytes.

---

## 1. Goals and non-goals

**Goals**
- Read a book's PDF in a focused, Ketaby-branded reader on desktop and mobile.
- Fetch bytes only after server-side authorization, including every subsequent range request.
- Keep B2 bucket names, object keys, credentials, and raw storage URLs out of the browser.
- Persist reading position per immutable asset version so a reader can resume after reload or on another device.
- Close the current public PDF endpoint and public download link so the reader is not bypassed.
- Keep the door open for the guide's future entitlement model (subscriptions, refunds, channels) without building it now.

**Non-goals for this build**
- EPUB rendering, highlights/notes, offline/PWA storage, native apps, or PDF editing/forms.
- DRM or file encryption. Protected delivery is access control, not DRM: a determined user can still screenshot or retain rendered pages.
- Subscriptions, sitewide access, channels, payment capture, refund allocation, or the full `Customer` schema.
- A universal PDF viewer. Only imported Ketaby PDFs are in scope.
- Public samples/previews. If wanted later, previews need their own policy and page-limited delivery.

---

## 2. Current baseline and gaps

| Area | What exists today | Implication |
| --- | --- | --- |
| PDF serving | `apps/catalog/views.py::b2_pdf` at `/api/b2/<slug>/download/` streams any catalogued PDF as an attachment. It has **no authentication, no entitlement check, and no `Range` support**. | Must be replaced before launch; it is a direct bypass of any reader access control. |
| Download UI | `BookPage.jsx` shows "Download PDF" to every visitor when `meta.pdf_url` exists (`apps/web/src/lib/books.js` derives it from `meta_data`). | Replace with an entitlement-aware "Read PDF" / "Continue reading" action. |
| Asset records | No `DigitalAsset` model. B2 file names and a raw bucket URL live in `Book.meta_data`, and `metaData` is exposed through GraphQL and requested by `apps/web/src/services/api.js`. | Introduce immutable asset rows and stop exposing B2 coordinates/raw URLs in public metadata. |
| Ownership | `Order` / `OrderItem` only. Guests can check out (`Order.user` is `null`). There is no real payment capture; `createOrder` writes orders as `placed`. | Use a minimal entitlement slice tied to signed-in orders; require sign-in for digital checkout. Treat `placed`/`fulfilled` as access-granting until billing exists. |
| Reading data | `UserBook` stores shelf status/rating/finished date. No reader, progress, bookmark, or asset-version records. | Add `ReadingProgress` (and later `Bookmark`) keyed to the user + asset. |
| Frontend | React 18 + Vite + Tailwind, state-based page switching in `StoreContext`, no router, no PDF library, no web test runner. | Add `pdfjs-dist`, a minimal `/read/<bookId>` route outside the storefront chrome, and Vitest for reader logic. |
| Auth | Same-origin session cookie + CSRF for GraphQL/REST through the Vite proxy (`/api`, `/graphql`). | Reuse the session. Binary reads use the session plus a short-lived reader ticket; no token in `localStorage`. |

---

## 3. Access rules for v1

| Question | v1 rule |
| --- | --- |
| Who can read? | An authenticated, active user with an active `Entitlement(scope="book")` for the book that includes the requested PDF asset. |
| How is access granted? | A signed-in order line containing a book with a PDF asset. A `pending` order gets a pending entitlement; `placed`/`fulfilled` gets an active one. Current `createOrder` writes `placed`, so new signed-in digital orders grant access immediately. |
| Guest checkout | **Blocked for reader-enabled books**, both in `CheckoutPage` and server-side in `createOrder`. Do not claim guest orders by matching email; there is no email verification. Physical-only orders may stay guest-capable. |
| Book unpublished or asset retired | Existing entitlements keep access. Unpublishing a book does not revoke a purchase; retiring an asset hides it from new sales but links on existing entitlements remain readable. |
| Order cancelled | Revoke the order's entitlements in the same transaction as `transition_order(... → cancelled)`. A fulfilled order cannot be cancelled. |
| Explicit revocation | Superuser-only staff action calling `revoke_entitlement(...)` with a reason and an audit `LogEntry`. Effective on the next range request. |
| Multiple purchases | A user may hold several entitlements for the same book (for example, bought twice); access exists while any one is active. |
| Payment caveat | There is no real payment capture yet. When billing lands, move activation from "order placed" to "payment captured" and route refunds/chargebacks through the same `revoke_entitlement` service. |
| Staff preview | Not included in v1. QA can use seeded entitlements; an audited staff preview path can be added later if operations needs it. |

**Ownership identity:** Use the existing `User` FK for now. When the guide's `Customer` / channel model is implemented, migrate the owner FK and add the `sitewide` subscription branch in one place: `library.services.access`.

---

## 4. Architecture

```
Browser (apps/web)
  ReaderPage + PDF.js worker
     │  GraphQL: readerSession, readingProgressSet, ...   (session cookie + CSRF)
     │  GET /api/reader/assets/<assetId>/content/
     │      Authorization: Bearer <short-lived ticket>
     │      Range: bytes=…  (PDF.js range loader)
     ▼
Django
  apps/library/views.py  ──►  library.services.access.can_read_asset(user, asset)  (rechecked every request)
     │                              │
     │                              └── Entitlement + EntitlementAsset + DigitalAsset
     ▼
  B2Client.open_download(file, headers={"Range": ...})  ──►  private Backblaze B2
     (streams 206 bytes back; never exposes bucket/key or redirects to B2)

Order lifecycle hooks (createOrder, transition_order)
     └── grant / activate / revoke entitlements in the same DB transaction
```

One authorization service (`library.services.access`) is used by ticket issuance, every range request, progress writes, and future download endpoints. The ticket is never the authority by itself.

---

## 5. Backend plan

### 5.1 Data model

Use existing `UUIDModel` / `TimestampedModel` conventions. Enforce invariants in model `clean()`/services and add database constraints where SQLite test compatibility allows; do not rely on DB-only behavior.

**`catalog.DigitalAsset`** (new)
- `id` UUID
- `book` FK `Book`, related name `digital_assets`
- `storage_bucket`, `storage_key`, `file_name`
- `format` (`pdf` for now; choices `pdf`, `epub`, `zip` for compatibility), `mime_type`
- `size_bytes` (> 0), `sha256` (64 lowercase hex), `version_label`
- `is_active` (default true), `position` (default 0), `created_at`
- Unique `(storage_bucket, storage_key)`; index `(book, is_active)`.

Rules:
- An asset row's storage coordinates and checksum are immutable. Replacing a file creates a new row/object key and retires the old row (`is_active=False`); it never edits an existing row.
- `version_label` comes from import metadata when available, otherwise a short checksum/date label.
- Asset rows are created only by the import/registration command, not through public APIs.

**`library.Entitlement`** (new)
- `id` UUID, `user` FK `User`, `scope` (`book` only in v1), `book` FK `Book`
- `order_item` one-to-one `OrderItem` (nullable for future staff grants)
- `status` (`pending`, `active`, `revoked`)
- `granted_at`, `expires_at` (nullable; `null` for purchases), `revoked_at`, `revocation_reason`
- `created_at`, `updated_at`
- Constraints: active rows require `granted_at` and no `revoked_at`; revoked rows require `revoked_at`; `revoked_at` only when revoked. Index `(user, book, status)` and `(user, status)`.

**`library.EntitlementAsset`** (new)
- `entitlement` FK, `asset` FK `DigitalAsset`, `book` FK `Book`
- Unique `(entitlement, asset)`.
- Validate `asset.book_id == entitlement.book_id` in the service and model `clean()`.

**`reading.ReadingProgress`** (new)
- `id` UUID, `user` FK `User`, `book` FK `Book`, `asset` FK `DigitalAsset`
- `locator` JSON (`{"page": <positive int>, "offsetRatio": <0..1, optional>}`)
- `progress_bps` integer from 0 to 10000
- `last_read_at` (server-set), `created_at`, `updated_at`
- Unique `(user, asset)`; index `(user, -last_read_at, -id)`.

**`reading.Bookmark`** (Phase 4, not in the first migration unless scheduled with it)
- `user`, `book`, `asset`, `locator` JSON, `label` (optional), timestamps; index `(user, book, -created_at)`.

### 5.2 Asset import and backfill

Extend `import_books_from_backblaze` (or add a sibling `register_digital_assets` command reused by it):
- For each matched PDF, create or reuse a `DigitalAsset` for that book/object key.
- Compute `size_bytes` and `sha256` by streaming the file once when registering a new asset (B2 list metadata provides neither SHA-256 nor reliable size in the current client). Re-imports of an unchanged row do no file download.
- Fix the existing flow where newly created books `continue` before asset metadata is written.
- If bytes at an existing key differ from the recorded asset (same key, different size/checksum), fail loudly and require uploading the replacement under a new key rather than mutating coordinates.
- Add an idempotent `backfill_pdf_reader` command that:
  1. Registers assets from current B2 metadata for existing books.
  2. Creates active entitlements + asset links for every existing `placed`/`fulfilled` order item with a non-null `user` and a PDF asset. Pending orders get pending entitlements; cancelled and guest orders are skipped.

Keep `meta_data["b2_pdf_file"]` temporarily for rollback/import compatibility, but no reader or download code reads it.

### 5.3 Entitlement lifecycle

Create `apps/api/apps/library/services/entitlements.py`:
- `grant_for_order(order)` — for each item with a null-deleted book and active PDF assets, create pending/active entitlement and link captured asset rows according to order status. Called inside `createOrder` after items exist.
- `activate_pending_for_order(order)` — on `pending → placed`.
- `revoke_for_order(order, reason)` — on cancellation, revoke non-revoked entitlements, preserving an earlier explicit revocation.
- `revoke_entitlement(entitlement, reason, actor)` — explicit staff revocation; sets `revoked_at`, status, reason, writes audit entry.

Integration points:
- `apps/graphql/mutations.py::CreateOrder`: wrap order + items + stock reservation + entitlement grants in one `transaction.atomic()`. Reject the mutation if any reader-enabled item is in the bag and the caller is anonymous.
- `apps/orders/services.py::transition_order`: call the library hooks inside the existing row-locked `transaction.atomic()` before it returns. This covers React admin and Django admin because both use this service.
- `CheckoutPage.jsx`: prompt sign-in before submitting an order containing PDF books; keep the server guard authoritative.
- Register a superuser-only revoke action in Django admin (transitional `/django-admin/` is sufficient for launch); add React admin library screens later if needed.

**Access service** — `apps/api/apps/library/services/access.py`:
- `resolve_access(user, book)` returns active entitlements and permitted assets.
- `can_read_asset(user, asset, *, entitlement=None)` verifies: authenticated active user, active entitlement for the asset's book with `granted_at <= now`, `revoked_at is null`, `expires_at is null or now < expires_at`, and an `EntitlementAsset` linking that exact asset.
- `select_reader_asset(user, book, requested_asset=None)`: explicit asset must be permitted; otherwise prefer the linked asset with the latest `ReadingProgress`, then the highest-position active linked asset, then any linked retired asset.
- `can_read` summaries for `BookType.readerAccess`: batch by book ids for the viewer in one query; never per-book queries in the catalogue list.

### 5.4 Reader session ticket

Add `apps/api/apps/library/reader.py`:
- `issue_reader_ticket(user, entitlement, asset)` signs a compact payload with Django signing (dedicated salt, e.g. `ketaby.reader.session.v1`):
  `{sub: user_id, ent: entitlement_id, asset: asset_id, exp: unix_seconds}`.
- TTL: `min(now + 15 minutes, entitlement.expires_at)`; refuse issuance if expiry is already past.
- The ticket is returned in the GraphQL response body, stored only in frontend memory, and sent in the `Authorization: Bearer <ticket>` header for content requests. Never put it in a URL/query string, localStorage, or logs.
- Tickets are stateless; revocation works because every content request re-runs `can_read_asset` against the database. If a ticket is valid but the entitlement was revoked, return 403.

### 5.5 Protected PDF delivery

URL: `GET|HEAD /api/reader/assets/<uuid:asset_id>/content/`

Request requirements:
- Valid Django session cookie for the user named in the ticket.
- `Authorization: Bearer <ticket>` matching the URL's asset.
- Optional single `Range` header (`bytes=start-end`, `bytes=start-`, `bytes=-suffix`).

Processing order:
1. Require authenticated session; otherwise 401.
2. Verify ticket signature, expiry, subject, asset, and entitlement linkage; otherwise 401.
3. Re-run access check for the user + entitlement + asset; if no longer permitted, 403 with a stable error code such as `access_revoked` or `access_expired`.
4. Load asset by id; unknown/unlinked asset is 404 (do not reveal whether an asset exists to unrelated users).
5. Parse range against `asset.size_bytes`; malformed, multi-range, or unsatisfiable requests get 416 with `Content-Range: bytes */<size>`. No range returns 200.
6. Stream from `B2Client.open_download(asset.storage_key, headers={"Range": ...})`. Extend `B2Client` so upstream HTTP error status is distinguishable (currently all `URLError`s become a generic `B2Error`).
7. Relay the upstream 206/200 as a streaming response; close upstream in `finally`; never buffer the full PDF in Django.

Response headers:
- `Content-Type: application/pdf` (or `asset.mime_type`)
- `Content-Disposition: inline; filename=...`
- `Accept-Ranges: bytes`
- `Content-Length`; for 206 also `Content-Range: bytes <start>-<end>/<total>`
- `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`
- No redirects, no B2 URLs, no storage bucket/key in headers or errors.

Upstream fallback: B2 download API supports `Range`; verify this against the real bucket. If upstream returns full 200 for a range request, discard bytes before `start` and stop after `end` so the client still gets a valid 206 (less efficient, but correct). Upstream failures return 502/503 with a generic JSON error; details go to server logs only. `HEAD` returns headers/status without a body, using stored size metadata.

Logging/metrics: asset id, status, range, bytes, latency, B2 failure reason. Never log tickets, cookies, PDF bytes, or storage keys.

### 5.6 GraphQL surface

Add `apps/api/apps/graphql/reader.py` and wire it into `apps/graphql/api.py`. Names follow existing camelCase conventions; omit `channel` until channels exist.

```graphql
# Extend BookType for entry-point buttons (viewer-specific, batched):
type ReaderAccess {
  canRead: Boolean!
  canDownload: Boolean!
  progressPage: Int
  progressBps: Int
}

# Mutation — requires session + CSRF like every other mutation.
readerSession(bookId: UUID!, assetId: UUID): ReaderSession

type ReaderSession {
  ticket: String!
  expiresAt: DateTime!
  book: ReaderBook!          # id, title, slug — returned even if the book is unpublished
  asset: ReaderAsset!        # id, format, versionLabel, sizeBytes
  permissions: ReaderPermissions!
  progress: ReaderProgress   # saved server progress for this asset, if any
  bookmarks: [ReaderBookmark!]!
}

# Mutations
readingProgressSet(assetId: UUID!, locator: ReaderLocatorInput!, progressBps: Int!): ReadingProgress
# Phase 4
bookmarkCreate(assetId: UUID!, locator: ReaderLocatorInput!, label: String): Bookmark
bookmarkDelete(id: UUID!): Boolean
myBookmarks(bookId: UUID!): [Bookmark!]!
# Phase 4: continueReading(...) / myLibrary(...) for Shelf and Orders entry points
```

`readerSession` behavior:
- Requires authenticated user; raises a clear GraphQLError (`UNAUTHENTICATED`, `READER_ACCESS_DENIED`, `ASSET_NOT_AVAILABLE`) without leaking storage details.
- Resolves the book regardless of `status` (purchases survive unpublishing); publication status only matters when acquiring a new entitlement.
- Selects/validates the asset via `select_reader_asset`.
- Returns a ticket for the selected asset and the current saved progress.

`readingProgressSet` behavior:
- Requires current reader access to the asset (401/403 if revoked or expired).
- Validates `locator.page >= 1`, optional `offsetRatio` within 0–1, and `progressBps` within 0–10000 in a dedicated service.
- Upserts on `(user, asset)` atomically (`update_or_create`, with an integrity-conflict retry/`ON CONFLICT` path for concurrent tabs); sets `last_read_at` from server time.
- Keeps records when access later ends.

### 5.7 Closing the public path and scrubbing metadata

At reader launch (behind the `PDF_READER_ENABLED` cutover):
- Remove `/api/b2/<slug>/download/` from `config/urls.py` and `catalog/views.py::b2_pdf`, or make it return 401/404. It must not stream anonymous PDFs.
- Remove the public "Download PDF" link on `BookPage` and the `pdfUrl` derivation in `lib/books.js`.
- Stop returning `b2_pdf_file`, `b2_pdf_url`, `b2_pdf_size_bytes`, and any bucket URL in public GraphQL `metaData`; strip those keys at the API boundary while keeping non-sensitive display metadata used by the storefront. The raw B2 URL currently stored by the importer is not usable without credentials, but storage coordinates should still stay private.
- Keep `B2Client` server-side only. If owner downloads are required, implement a separate authorized download endpoint or the guide's `DownloadGrant` flow; do not reopen the anonymous route.

### 5.8 Admin

- Register `DigitalAsset` (read-only list/detail showing book, format, version, size, checksum, active flag, key/bucket for superusers), `Entitlement`, and `ReadingProgress` (read-only) in Django admin for launch.
- Add a superuser-only `Revoke access` action on `Entitlement` (with reason, logged via `LogEntry`). React admin library pages can follow after launch.

---

## 6. Frontend plan

### 6.1 Dependencies and bundling

- Add `pdfjs-dist` as a production dependency, pinned and lockfile-committed. Use matching `pdf` and worker versions; import the worker via Vite's `?url` or copy it locally. Do **not** load PDF.js or cmaps from a CDN.
- Copy/import PDF.js text-layer CSS and optional CMaps/standard fonts from the package so production does not depend on external assets. Verify CSP allows the worker (`worker-src 'self' blob:`) if a CSP is added.
- Pass `isEvalSupported: false` and avoid XFA/JavaScript execution features in the PDF.js load options.
- Add Vitest + Testing Library + jsdom for reader logic (matching the admin app's test approach). Unit tests mock PDF.js; the real viewer gets a manual browser QA matrix (and Playwright only if the repo adopts browser tests).

### 6.2 Route and shell

- Route: `/read/<bookUuid>` using the existing History API, with `popstate` handling in a small route helper. Do not introduce a full router solely for this page.
- `App.jsx` renders `ReaderPage` without `Header`, `Footer`, or `JournalModal` when the path starts with `/read/`; storefront pages keep their current state-based navigation.
- Production static hosting must rewrite `/read/*` to `index.html` (Vite dev/preview already do). If hosting cannot rewrite, fall back to `/?read=<uuid>` without changing the reader internals.
- `ReaderPage` does not depend on `StoreContext.books`: the book UUID in the URL drives `readerSession`, which returns book/title/asset data even for withdrawn books. This makes direct links and reloads work.
- Add a `returnTo` target to sign-in flow so opening a shared `/read/...` link while signed out returns to the reader after login. The reader shows a sign-in gate instead of failing silently.

Suggested files:

```
apps/web/src/reader/
  ReaderPage.jsx          # load/session state, gate/error/revoked dialogs, layout
  ReaderToolbar.jsx       # back, title, page nav, zoom, fit, fullscreen, panels
  ReaderViewport.jsx      # windowed continuous-scroll page list + observers
  PdfPage.jsx             # canvas + text layer rendering for one page
  ReaderSidebar.jsx       # bookmarks (Phase 4), outline/search (Phase 4)
  readerApi.js            # readerSession, progress, content URL helpers
  pdfSource.js            # authenticated range loader / PDF.js transport adapter
  useReaderDocument.js    # PDF.js load, page dimensions, cancellation
  useReadingProgress.js   # current page, local mirror, debounced server sync
  useReaderShortcuts.js   # keyboard bindings
  reader.css              # reader-only layout/text-layer styles
```

Export/reuse the existing API root/CSRF helpers from `services/api.js` (or add a small `apiUrl()` helper) rather than duplicating auth logic.

### 6.3 Authenticated PDF loading

1. Call `readerSession(bookId, assetId?)`; receive ticket, asset id, expiration, server progress, and permissions. Show a full-screen loading state while waiting.
2. Fetch an initial byte range (for example `bytes=0-65535`) from `/api/reader/assets/<assetId>/content/` with `credentials: 'include'` and `Authorization: Bearer <ticket>`. Read the total size from `Content-Range`; handle small files that return 200.
3. Feed PDF.js through a range loader (wrap PDF.js's `PDFDataRangeTransport` or an equivalent adapter) that requests later ranges through the same endpoint and calls `onDataRange(begin, chunk)`. Use `rangeChunkSize` around 64 KiB and disable auto-fetch so opening a large PDF does not download every byte.
4. On a 401 from an expired ticket, the loader requests a fresh ticket via `readerSession` once and retries the range without reloading the document or losing the page. On 403 (`access_revoked` / `access_expired`) or a failed refresh, stop loading and show a blocking "Access ended" dialog.
5. Abort all in-flight fetches on unmount or when opening another book; never persist tickets.

If the custom range transport proves unstable during Phase 3, fall back to `getDocument({ url, httpHeaders: { Authorization }, withCredentials: true })` and reopen the document at the current page when a ticket expires. Do not fall back to a public URL.

### 6.4 Rendering and controls

- **Layout:** continuous vertical scroll of pages on a dark `moss` stage, centered pages with subtle shadow, paper-like page surfaces, compact top toolbar, and a small page indicator pinned at the bottom on mobile.
- **Windowed rendering:** render only pages near the viewport (plus a small margin); keep correctly sized placeholders for unrendered pages to avoid scroll jumps. Use `IntersectionObserver` and `ResizeObserver`.
- **Canvas quality:** size canvases by CSS size × `devicePixelRatio` capped at 2; cancel stale render tasks on zoom/resize; release canvases and object URLs for pages far outside the window. Render one or two tasks at a time to keep scrolling responsive.
- **Text layer:** render PDF.js's text layer for visible pages so text is selectable and exposed to assistive tech. Search is Phase 4.
- **Toolbar actions (v1):** back to book, title, previous/next page, editable page number / total, zoom out/in, fit width (default), fit page, fullscreen. Disable controls that are unavailable; keep buttons at least 44 px on touch layouts.
- **Keyboard:** `←`/`→` and `PageUp`/`PageDown` for pages, `Home`/`End` for first/last page, `+`/`-`/`0` for zoom/reset, `f` for fullscreen (when focus is not in an input, and ignore modifier combos). Toolbar buttons have accessible names; page changes are announced via a polite live region when appropriate.
- **Error/loading states:** toolbar/title skeleton while opening, blank-page skeleton while rendering, "Could not load this PDF" with retry, offline indicator with retry, access-ended dialog linking back to the book/shelf.
- **Visual style:** reuse the existing palette tokens (`moss`, `paper`, `surface`, `ink`, `brass`, `line`, DM Sans/Fraunces/Newsreader) rather than introducing a second design system.

### 6.5 Reading progress and resume

- Compute current page as the page occupying the viewport center/majority; derive `progressBps = round((page - 1) / max(totalPages - 1, 1) * 10000)` (single-page PDFs count as complete when viewed). Locator: `{ page, offsetRatio }`, where `offsetRatio` is optional normalized position within the page.
- On page change: update local state immediately, write a local mirror keyed by `assetId` (for instant resume/offline tolerance), then debounce the server save by about 1 second. Also save periodically while reading (about 30 seconds) and on `visibilitychange`/`pagehide` using `fetch(..., { keepalive: true })` with CSRF.
- On open: use `/read/...` session progress for cross-device resume; if a newer unsynced local entry exists for the same asset, use it and flush it to the server. Never apply progress from a different asset version.
- Retry failed saves with backoff; keep the latest local value; do not block reading on a failed progress request. If access has ended, stop saving but leave existing records intact.
- Progress is per immutable `assetId`, so a replaced PDF starts with its own position. The asset chooser prefers the previously read linked asset.
- Do not automatically change `UserBook` shelf status when opening/finishing; that remains a separate product decision.

### 6.6 Entry points

- **`BookPage`:** extend the book query with `readerAccess`. For an owner with a PDF show a primary "Read PDF" button, or "Continue reading · page N" when progress exists; otherwise show no PDF link (signed-out users can still add to bag/buy). Remove the unconditional public download link.
- **Shelf / Orders (Phase 4):** add `continueReading` / `myLibrary` so owned PDFs appear with progress and a "Continue reading" action. BookPage + direct URL is sufficient for launch.
- **After checkout:** optional "Read now" shortcut on the confirmation/order list when the order contains a PDF and the user is signed in.
- **Sign-in return:** preserve the intended reader URL through sign-in and return to it after success.

---

## 7. Delivery phases

Sequence matters: do not expose real PDFs in a new UI before protected delivery exists. Phases 1–2 can be built without changing the storefront; Phase 3 turns the reader on and closes the old public path.

### Phase 1 — Access foundation (backend, size M/L)

- Add `DigitalAsset`, `Entitlement`, `EntitlementAsset`, `ReadingProgress` models + migrations.
- Update the B2 importer to register immutable PDF assets; fix new-book asset sync; add checksum/size registration.
- Add library services (`grant_for_order`, `activate_pending_for_order`, `revoke_for_order`, `revoke_entitlement`, access resolution) and hooks in `createOrder` / `transition_order`.
- Require sign-in for reader-enabled items at checkout (server + UI); make `createOrder` atomic with stock reservation and grants.
- Add `backfill_pdf_reader` command; add transitional Django admin registration and superuser revoke action.

**Done when:** backfill is idempotent and grants exactly signed-in `placed`/`fulfilled` orders; tests cover pending→placed, cancel→revoke, explicit revoke, guest rejection, asset retired-but-readable, and unpublished-book access.

### Phase 2 — Protected delivery (backend, size M)

- Implement `issue_reader_ticket`, `GET|HEAD /api/reader/assets/<uuid>/content/`, range parsing/relaying, upstream B2 error handling, response headers, and error codes.
- Add `readerSession`, `readingProgressSet`, and batched `BookType.readerAccess` to GraphQL.
- Verify Range requests against the real B2 bucket and add a local/fake upstream test double.
- Scrub storage coordinates/raw B2 URLs from public `metaData`; gate the old `/api/b2/<slug>/download/` route behind the launch switch/removal (keep it available only while the feature flag is off pre-launch, never after reader launch).
- Add `PDF_READER_ENABLED` setting (default off until Phase 3 launch) controlling reader endpoints and UI visibility.

**Done when:** automated tests cover ticket expiry/tampering/ownership, per-request revocation, 200/206/416/HEAD ranges, upstream fallback, no storage leaks, and progress validation/upsert. Real-bucket smoke test confirms 206 responses and no full-file transfer for a mid-file range.

### Phase 3 — Reader UI + resume, launch (size L)

- Add `pdfjs-dist`, worker/text-layer bundling, Vitest setup.
- Build `/read/<bookUuid>` route, standalone shell, sign-in gate/return, and error/revoked states.
- Implement authenticated range loading with silent ticket refresh and abort handling.
- Implement windowed continuous scrolling, canvas rendering, text layer, page navigation, zoom/fit/fullscreen, keyboard shortcuts, responsive toolbar, and accessibility details.
- Implement progress local mirror + debounced server sync + resume across reload/device.
- Update `BookPage` CTA, remove public download UI, update `lib/books.js`, require sign-in UX for digital checkout, scrub any frontend reliance on raw PDF metadata.
- Launch behind `PDF_READER_ENABLED`; remove/gate off the anonymous `/api/b2/<slug>/download/` route at cutover.

**Done when:** the launch checklist below passes with the flag on and anonymous PDF access is no longer possible.

### Phase 4 — Follow-on reading features (size M/L, after launch)

- Outline/TOC navigation from PDF.js, bookmarks CRUD + sidebar.
- Text search with in-document match navigation.
- `continueReading` / `myLibrary` on Shelf and Orders with progress and restart behavior.
- Optional owner-only download (same entitlement check / guide's `DownloadGrant`), thumbnail rail, reading stats.
- Later, separately planned: highlights/notes, EPUB, subscriptions/sitewide access, offline/PWA, DRM/encryption.

---

## 8. Test and QA plan

**Django tests (new tests for `library`, `reading`, reader views, and updated order tests)**
- Access: signed-in owner with active entitlement can read; anonymous, other user, pending, cancelled, revoked, expired, and unlinked asset denied; unpublished book / retired linked asset still readable; explicit revoke blocks immediately.
- Order hooks: `createOrder` grants only for signed-in reader-enabled items; guest digital order rejected; order + stock + entitlement rollback together on failure; `pending → placed` activates; cancel revokes once; cancellation after explicit revoke preserves the original revocation; fulfilled cannot be cancelled; backfill skips guest/cancelled and is idempotent.
- Tickets: expired, tampered, foreign user, wrong asset, wrong session, and valid-ticket-after-revoke cases.
- Content endpoint: mocked B2 covers 200, 206 for open/closed/suffix ranges, 416, HEAD, upstream-ignores-Range fallback, upstream failure; headers include correct `Content-Range`, `Content-Length`, `Accept-Ranges`, `Cache-Control`; no bucket/key in body or headers; only GET/HEAD allowed.
- Progress: auth required, access required for writes, validation of page/offset/progress, unique upsert and concurrent-write handling, server-set `last_read_at`, per-asset scoping.
- Catalogue: `readerAccess` correct for anonymous/owner/non-owner and does not produce N+1 queries; `metaData` no longer contains storage fields.

**Frontend tests**
- Pure helpers: progress formula, locator normalization, ticket/range URL handling, range loader retry-on-401 and stop-on-403, deepest-visible-page selection, local/server progress reconciliation.
- Components (PDF.js mocked): loading/gate/revoked states, page input bounds, zoom controls, keyboard shortcuts ignored inside inputs, toolbar labels, progress debounce, unmount abort.
- `npm run build` must pass; inspect the built bundle for the worker and text-layer assets under the app origin.

**Manual/browser QA matrix before launch**
- Desktop Chrome, Firefox, Safari (latest) and iOS Safari / Android Chrome.
- Signed-in owner opens from BookPage and direct URL, turns pages, jumps via page input, zooms/fits, fullscreen, reloads mid-book, resumes on another browser session.
- Non-owner/guest sees no PDF; revoking entitlement mid-session stops the next range; expired ticket refreshes transparently; book unpublished after purchase still opens.
- Large PDF (largest in the B2 bucket) on a throttled connection: first page appears before full download, scrolling stays responsive, memory does not grow unboundedly.
- Keyboard-only run and basic screen-reader check via text layer; 200% zoom; touch targets.
- B2 unavailable/offline shows retry, not a blank screen.

**Launch checklist**
- [ ] Backfill completed in the target environment; counts reviewed.
- [ ] Anonymous `/api/b2/<slug>/download/` returns 401/404 or is removed; no public download link remains.
- [ ] Guest checkout blocked for reader-enabled items; no guest order silently loses access expectation (UI explains sign-in).
- [ ] Real B2 Range test passes; production build serves PDF.js worker/text layer locally.
- [ ] Revocation, expiry refresh, resume, and access-ended flows verified in a browser.
- [ ] No tickets, cookies, B2 keys/URLs, or PDF bytes in logs or client payloads; `metaData` scrubbed.
- [ ] Rollback (`PDF_READER_ENABLED=0`) hides/disables reader entry points and APIs without restoring anonymous PDF delivery.
- [ ] Runbook notes: asset registration/backfill, revoke command/action, B2 outage behavior.

---

## 9. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Legacy route bypasses the reader | Remove/gate `/api/b2/<slug>/download/` and the public link at launch; test anonymous 401/404. |
| B2 Range behavior or latency differs in practice | Verify against the real bucket in Phase 2; test fake upstream; fallback trim for ignored ranges; stream, never buffer, in Django. |
| Long reading sessions outlive a ticket | 15-minute tickets refreshed transparently by the range loader on 401; 403 is treated as access ended, not retried. |
| Revocation does not stop already loaded pages | Next range fetch rechecks the DB; document that already-rendered pages cannot be clawed back without DRM. |
| Entitlement drift across admin/order paths | Single lifecycle service; hooks live inside existing atomic order service; idempotent backfill; tests for both admin and GraphQL paths. |
| Large PDFs exhaust mobile canvas memory | Windowed rendering, DPR cap, cancel stale tasks, release offscreen canvases, verify largest PDF on real mobile devices. |
| PDF.js worker/CSP/static path breaks in production | Bundle worker/cmaps locally; smoke-test production build; document required CSP directives. |
| PDF.js security or compatibility regressions | Pin and regularly update `pdfjs-dist`; disable eval/XFA; PDFs come from the trusted import pipeline. |
| Current order statuses are not real payment | State the limitation clearly; activation moves to captured payments when billing lands; keep revoke as the one access-removal path. |
| Lost download feature after removing public link | Decide download policy before launch; if needed, add owner-only download using the same entitlement check in Phase 2/3. |

---

## 10. Recommended defaults for open decisions

| Decision | Recommendation |
| --- | --- |
| Digital checkout sign-in | Require sign-in; never auto-claim orders by email. |
| Public download link | Remove at reader launch. Add an owner-only download later only if product wants it. |
| Reading mode | Continuous vertical scroll with fit-width default; fit-page and zoom controls; single-page mode only if requested later. |
| Reader URL | `/read/<bookUuid>` with History API; require a hosting rewrite for `/read/*`; use `/?read=<uuid>` only if hosting cannot rewrite. |
| Previews / open access | None in v1; design a separate page-limited preview policy if needed. |
| Staff preview | Not in v1; use seeded entitlements for QA, add audited preview later if operations needs it. |
| DRM | Out of scope; protected delivery only. |
| Progress conflict handling | Last write wins after local-unsynced preference; progress is per asset; keep old records after access ends. |

---

## 11. Out of scope / later

EPUB reader, highlights and notes, social annotations, subscriptions/sitewide entitlement and channels, payment-settled activation/refunds, public previews, offline downloads/PWA, text-to-speech, native apps, PDF editing/forms, file encryption/DRM, and React admin library management screens (Django admin fallback is enough for launch).
