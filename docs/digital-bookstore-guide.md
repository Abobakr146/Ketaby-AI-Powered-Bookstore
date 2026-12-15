# Digital bookstore architecture and schema

Django modular monolith · PostgreSQL 16+ · GraphQL

Customers can buy an ebook, subscribe to read the eligible catalog, or do both. `orders` records individual purchases, and `subscriptions` manages memberships and billing periods. `billing` owns the financial record, payment attempts, verified payment outcomes, and refunds for both purchases and subscription periods. `library` authorizes reading and downloads through one entitlement model. `reading` keeps each customer’s progress, bookmarks, highlights, and saved books.

This guide updates the original `digital-bookstore-guide.md` and `digital-bookstore.sql` using the decisions from *Django Architecture Design*. It specifies 34 domain tables. Django apps own their models and migrations, including PostgreSQL-specific constraints.

- [Project structure](#project-structure)
- [Schema conventions](#schema-conventions)
- [Table definitions](#table-definitions)
- [Workflows](#workflows)
- [GraphQL API](#graphql-api)
- [Django migrations](#django-migrations)

## Scope and product rules

- Customers sign in through an external identity provider. Each book row is one sellable edition in one language, with one tax-exclusive purchase price per sales channel. Each checkout and order can contain one personal licence per book.
- A purchase captures the active file versions at order placement. A subscription gives time-limited platform reading of current reader-compatible assets on active, eligible books published in the subscription’s channel. `book.subscription_eligible` is global and defaults to `false`. A customer can buy a book to keep while reading it through a subscription.
- This design uses one open membership per customer and channel, monthly or annual pricing, and cancellation at the end of the funded period. Existing memberships retain their selected price version. Initial and renewal windows use UTC calendar boundaries from the first quoted start. Trials, grace periods, and in-place plan changes are outside this version.
- A purchase can remain usable after the book is unpublished or archived, and after a captured asset is retired. The current book `access_mode` governs future download requests. A rights withdrawal that must stop existing access requires explicit revocation. Purchases remain accessible in the personal library across storefront channels.
- Money uses signed 64-bit integer minor units with nonnegative amounts enforced where appropriate. The channel fixes the currency, and the currency defines its minor-unit exponent. Taxes, discounts, and billing evidence are snapshotted. For EGP with exponent 2, `19900` is EGP 199.00.
- External services provide identity, payment processing, tax calculation, and private object storage. The domain covers digital fulfilment, personal licences, and payment outcomes. Inventory, shipping, gift licences, institutional licences, promotion rules, and general-ledger accounting are outside scope.

## Project structure

```text
digital-bookstore/
├── manage.py
├── pyproject.toml
├── README.md
└── bookstore/
    ├── __init__.py
    ├── config/
    │   ├── settings.py
    │   ├── urls.py
    │   ├── asgi.py
    │   └── celery.py
    ├── accounts/          # Customer
    ├── catalog/           # Publisher, Author, Book, BookAuthor, Category, BookCategory, DigitalAsset
    ├── channels/          # Currency, Channel, BookChannel
    ├── reviews/           # BookReview
    ├── checkout/          # Checkout, CheckoutLine
    ├── orders/            # SalesOrder, OrderLine
    ├── subscriptions/     # SubscriptionPlan, SubscriptionPlanPrice, Subscription, SubscriptionPeriod
    ├── billing/           # BillingRecord, Payment, PaymentEvent, Refund, RefundLine
    ├── library/           # Entitlement, EntitlementAsset, DownloadGrant
    ├── reading/           # ReadingProgress, Bookmark, Highlight, SavedBook
    ├── events/            # WebhookInbox, OutboxEvent
    ├── workflows/
    │   ├── purchase.py
    │   ├── payment_confirmation.py
    │   ├── refund_confirmation.py
    │   ├── subscription_start.py
    │   ├── subscription_renewal.py
    │   └── subscription_cancellation.py
    ├── graphql/
    │   ├── schema.py
    │   └── context.py
    ├── integrations/
    │   ├── identity/
    │   ├── payment_providers/
    │   ├── storage/
    │   └── tax/
    └── common/
        ├── money.py
        └── exceptions.py
```

Register the 11 domain apps in `INSTALLED_APPS`. Each app has `__init__.py`, `apps.py`, `models/`, `migrations/`, and `tests/`. Add `services/` for writes, `selectors.py` for reads, `graphql/` for its API fields, `admin.py` for staff operations, and `tasks.py` for worker entry points where applicable. Import each model in the app’s `models/__init__.py` so Django discovers it. `config`, `workflows`, root `graphql`, `integrations`, and `common` are Python packages. [Django model packages](https://docs.djangoproject.com/en/5.2/topics/db/models/#organizing-models-in-a-package)

```text
bookstore/library/
├── __init__.py
├── apps.py
├── models/
│   ├── __init__.py
│   ├── entitlement.py
│   ├── entitlement_asset.py
│   └── download_grant.py
├── services/
│   ├── __init__.py
│   ├── access.py
│   ├── entitlements.py
│   ├── downloads.py
│   └── reader.py
├── selectors.py
├── graphql/
├── migrations/
│   ├── __init__.py
│   ├── 0001_initial.py
│   └── 0002_composite_constraints.py
└── tests/
```

Use these modules within the standard app layout.

| App | `models/` modules | `services/` modules |
|---|---|---|
| `subscriptions` | `plan.py`, `plan_price.py`, `subscription.py`, `subscription_period.py` | `plans.py`, `activation.py`, `renewal.py`, `cancellation.py` |
| `billing` | `billing_record.py`, `payment.py`, `payment_event.py`, `refund.py`, `refund_line.py` | `records.py`, `payments.py`, `refunds.py` |
| `library` | `entitlement.py`, `entitlement_asset.py`, `download_grant.py` | `entitlements.py`, `access.py`, `reader.py`, `downloads.py` |
| `reading` | `reading_progress.py`, `bookmark.py`, `highlight.py`, `saved_book.py` | `progress.py`, `annotations.py`, `saved_books.py` |

The calling API, worker, or staff action invokes a workflow for changes spanning multiple apps. Workflows establish the transaction and call each owning app’s service. Provider adapters normalize external identifiers and outcomes. The GraphQL layer authenticates and validates input, then calls selectors, services, and workflows. Every content delivery path calls `library.services.access`.

## Schema conventions

- Table headings give the physical `db_table` name. Column names are physical names, so a Django `ForeignKey` named `book` maps to `book_id`. `FK table` means a reference to `table.id`, except references to `currency` use `currency.code`. `CFK` is a composite foreign key. `UQ` is a unique constraint. Tuples list columns in lookup order. For a CFK, an omitted target tuple matches the source column order and names where evident.
- Columns are `NOT NULL` unless marked `?`. `id` is a `uuid` primary key with a random UUID default wherever listed. `ts` means `timestamptz`. `created_at` and `updated_at` are non-null `ts` initialized to database time, and `updated_at` changes on writes. `json object` is `jsonb` with a `jsonb_typeof(...) = 'object'` check. Numeric amounts use `bigint` unless another type is specified.
- **Money snapshot** expands to `subtotal_minor bigint` ≥ 0, `discount_minor bigint` default `0` in `[0, subtotal_minor]`, `tax_minor bigint` default `0` ≥ 0, and `total_minor bigint` stored as `subtotal_minor - discount_minor + tax_minor`. `total_minor` is database-generated. All currency-matched snapshots use the same units. [Django `GeneratedField`](https://docs.djangoproject.com/en/5.2/ref/models/fields/#generatedfield)
- Status and choice lists below are database checks as well as Django choices. An index listing supplements the PK and UQ indexes and ordinary Django FK indexes. Historical parents use Django `PROTECT` and database `NO ACTION` FKs. Archive, disable, or unpublish historical records. Explicit service operations handle removal of mutable child records.
- The five legacy join tables with composite primary keys (`book_author`, `book_category`, `book_channel`, `refund_line`, `entitlement_asset`) use UUID primary keys with the original tuples retained as unique keys. This supports ordinary Django model references and admin workflows. Composite FKs still enforce cross-table matching. [Django composite primary keys](https://docs.djangoproject.com/en/5.2/topics/composite-primary-key/) · [PostgreSQL constraints](https://www.postgresql.org/docs/16/ddl-constraints.html)

## Table definitions

### `accounts`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Customer` · `customer` | `id`; `auth_issuer text`; `auth_subject text`; `email text`; `display_name text?`; `status text = active`; `created_at`; `updated_at` | UQ `(auth_issuer, auth_subject)`. Status `active`, `disabled`. Index `lower(email)` for lookup. Email may change and may be shared across identities. |

### `catalog`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Publisher` · `publisher` | `id`; `name text`; `website_url text?`; `logo_url text?` | PK. |
| `Author` · `author` | `id`; `name text`; `slug text`; `biography text?`; `photo_url text?` | UQ `slug`. |
| `Book` · `book` | `id`; `publisher_id uuid?` FK `publisher`; `title text`; `subtitle text?`; `slug text`; `sku text`; `isbn13 text?`; `licence_terms text`; `access_mode text = downloadable`; `description text?`; `language_code text`; `edition text?`; `publication_date date?`; `cover_url text?`; `status text = draft`; `metadata json object = {}`; `subscription_eligible bool = false`; `created_at`; `updated_at` | UQ `slug`, `sku`, and non-null `isbn13`. ISBN shape is 13 ASCII digits. Access mode `downloadable`, `platform_only`. Status `draft`, `active`, `archived`. GIN search index on `to_tsvector('simple', coalesce(title, '') \|\| ' ' \|\| coalesce(description, ''))`. |
| `BookAuthor` · `book_author` | `id`; `book_id uuid` FK `book`; `author_id uuid` FK `author`; `role text = author`; `position integer = 0` | UQ `(book_id, author_id, role)`. Role `author`, `editor`, `translator`, `illustrator`. `position >= 0`. |
| `Category` · `category` | `id`; `parent_id uuid?` FK `category`; `name text`; `slug text` | UQ `slug`. `parent_id` must differ from `id` when present. Catalog service rejects longer cycles. |
| `BookCategory` · `book_category` | `id`; `book_id uuid` FK `book`; `category_id uuid` FK `category` | UQ `(book_id, category_id)`. |
| `DigitalAsset` · `digital_asset` | `id`; `book_id uuid` FK `book`; `storage_bucket text`; `storage_key text`; `file_name text`; `format text`; `mime_type text`; `size_bytes bigint`; `sha256 text`; `version_label text`; `is_active bool = true`; `position integer = 0`; `created_at` | UQ `(storage_bucket, storage_key)` and `(book_id, id)`. Format `epub`, `pdf`, `zip`. Size > 0, SHA-256 is 64 lowercase hex characters, position ≥ 0. Partial index `(book_id)` where active. |

`Publisher.logo_url` stores an optional public image URL. Use a nullable Django `TextField` with `blank=True` and validate that a supplied URL uses HTTP or HTTPS.

`Author.biography` stores the optional **About the author** text. GraphQL exposes it as `Author.about` and returns `null` when the biography is absent.

Assets use immutable object keys. Replacing a file creates a new row and key. EPUB and PDF are reader formats in this version. ZIP is a downloadable purchase asset. Validate storage metadata, format, and checksum before publication. Validate supplied ISBN check digits in the catalog service.

### `channels`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Currency` · `currency` | `code text` PK; `minor_unit_exponent smallint` | Code matches `^[A-Z]{3}$`. Exponent 0–4 and immutable after use. |
| `Channel` · `channel` | `id`; `slug text`; `name text`; `currency_code text` FK `currency`; `is_active bool = true` | UQ `slug` and `(id, currency_code)`. Currency is stable after use. |
| `BookChannel` · `book_channel` | `id`; `book_id uuid` FK `book`; `channel_id uuid` FK `channel`; `price_minor bigint`; `is_published bool = false`; `available_from ts?`; `available_until ts?`; `updated_at` | UQ `(book_id, channel_id)`. Price ≥ 0. When both boundaries exist, `available_until > available_from`. Availability uses inclusive start and exclusive end. |

### `reviews`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `BookReview` · `book_review` | `id`; `book_id uuid` FK `book`; `customer_id uuid` FK `customer`; `rating smallint`; `title text?`; `body text?`; `status text = pending`; `created_at`; `updated_at` | UQ `(book_id, customer_id)`. Rating 1–5. Status `pending`, `published`, `rejected`. Partial index `(book_id, created_at DESC, id DESC)` where published. |

### `checkout`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Checkout` · `checkout` | `id`; `customer_id uuid` FK `customer`; `channel_id uuid` FK `channel`; `status text = open`; `billing_details json object = {}`; `expires_at ts = now + 7 days`; `created_at`; `updated_at` | UQ `(id, channel_id)` and `(id, customer_id, channel_id)`. Status `open`, `completed`, `expired`, `abandoned`. Index `(customer_id, created_at DESC)`. |
| `CheckoutLine` · `checkout_line` | `id`; `checkout_id uuid` FK `checkout`; `channel_id uuid` FK `channel`; `book_id uuid` FK `book`; `created_at` | UQ `(checkout_id, book_id)`. CFKs `(checkout_id, channel_id)` → `checkout(id, channel_id)` and `(book_id, channel_id)` → `book_channel(book_id, channel_id)`. Index `(book_id, channel_id)`. |

### `orders`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `SalesOrder` · `sales_order` | `id`; `number bigint` from the order-number sequence; `checkout_id uuid` FK `checkout`; `customer_id uuid` FK `customer`; `channel_id uuid` FK `channel`; `currency_code text` FK `currency`; `customer_email text`; `billing_snapshot json object = {}`; `status text = pending`; `payment_status text = unpaid`; money snapshot; `placed_at ts = now`; `paid_at ts?`; `cancelled_at ts?` | UQ `number`, `checkout_id`, `(id, customer_id, channel_id)`, and `(id, customer_id, channel_id, currency_code, total_minor)`. CFKs `(checkout_id, customer_id, channel_id)` → `checkout(id, customer_id, channel_id)` and `(channel_id, currency_code)` → `channel(id, currency_code)`. Status `pending`, `completed`, `cancelled`. Payment status mirrors the billing status enum below. Indexes `(customer_id, placed_at DESC)` and `(channel_id, currency_code)`. |
| `OrderLine` · `order_line` | `id`; `order_id uuid` FK `sales_order`; `customer_id uuid` FK `customer`; `channel_id uuid` FK `channel`; `book_id uuid` FK `book`; `book_title text`; `sku text`; `licence_terms text`; money snapshot; `tax_details json object = {}` | UQ `(order_id, book_id)`, `(id, order_id)`, and `(id, customer_id, book_id)`. CFKs `(order_id, customer_id, channel_id)` → `sales_order(id, customer_id, channel_id)` and `(book_id, channel_id)` → `book_channel(book_id, channel_id)`. Index `(book_id, channel_id)`. |

Order and line descriptions, identities, channel, tax evidence, and monetary snapshots are immutable after placement. The workflow requires at least one line and checks that header subtotal, discount, and tax equal the respective line sums. `paid_at` records first settlement and `cancelled_at` records order cancellation. Financial status can change after fulfilment.

### `subscriptions`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `SubscriptionPlan` · `subscription_plan` | `id`; `name text`; `slug text`; `description text?`; `access_scope text = sitewide`; `allow_downloads bool = false`; `is_active bool = true`; `created_at`; `updated_at` | UQ `slug`. Version-one checks fix `access_scope` to `sitewide` and `allow_downloads` to `false`. |
| `SubscriptionPlanPrice` · `subscription_plan_price` | `id`; `plan_id uuid` FK `subscription_plan`; `channel_id uuid` FK `channel`; `currency_code text` FK `currency`; `price_minor bigint`; `billing_interval text`; `interval_count smallint = 1`; `is_active bool = true`; `created_at` | Price ≥ 0. Interval `month`, `year` and count > 0. CFK `(channel_id, currency_code)` → `channel(id, currency_code)`. UQ `(id, channel_id, currency_code)`. Partial UQ `(plan_id, channel_id, billing_interval, interval_count)` where active. |
| `Subscription` · `subscription` | `id`; `customer_id uuid` FK `customer`; `plan_price_id uuid` FK `subscription_plan_price`; `channel_id uuid` FK `channel`; `currency_code text` FK `currency`; `start_idempotency_key text`; `status text = pending`; `provider text?`; `provider_account text?`; `provider_subscription_id text?`; `started_at ts?`; `current_period_start ts?`; `current_period_end ts?`; `cancel_at_period_end bool = false`; `cancelled_at ts?`; `ended_at ts?`; `created_at`; `updated_at` | Status `pending`, `active`, `past_due`, `cancelled`, `expired`. CFK `(plan_price_id, channel_id, currency_code)` → `subscription_plan_price(id, channel_id, currency_code)`. UQ `(customer_id, start_idempotency_key)`, `(id, customer_id)`, and `(id, customer_id, plan_price_id, channel_id, currency_code)`. Partial UQ `(customer_id, channel_id)` for `pending`, `active`, `past_due`. UQ `(provider, provider_account, provider_subscription_id)`. Provider and account are both present or both null, and an external subscription ID requires both. Current bounds are both null or both set, with end > start. A cancelled or expired row requires `ended_at`. |
| `SubscriptionPeriod` · `subscription_period` | `id`; `subscription_id uuid` FK `subscription`; `customer_id uuid` FK `customer`; `plan_price_id uuid` FK `subscription_plan_price`; `channel_id uuid` FK `channel`; `currency_code text` FK `currency`; `period_start ts`; `period_end ts`; `billing_snapshot json object = {}`; `tax_details json object = {}`; money snapshot; `status text = pending`; `paid_at ts?`; `activated_at ts?`; `voided_at ts?`; `created_at`; `updated_at` | Status `pending`, `paid`, `failed`, `void`. End > start. `paid_at` is set exactly when status is `paid`. A `void` period requires `voided_at`. A paid period can also have `voided_at` to block application while keeping its settlement history. If `activated_at` is set, status is `paid`, `voided_at` is null, and `period_start <= activated_at < period_end`. UQ `(subscription_id, period_start)` and `(id, customer_id, channel_id, currency_code, total_minor)`. CFK `(subscription_id, customer_id, plan_price_id, channel_id, currency_code)` → `subscription(id, customer_id, plan_price_id, channel_id, currency_code)`. Exclusion constraint on subscription equality and overlap of `tstzrange(period_start, period_end, '[)')`. |

Price amount, currency, and interval are immutable. Replace a price by retiring the old row and publishing a new one in one transaction. Deactivation controls new sales. The subscription service preserves the agreed price version. Each period’s dates, financial terms, and billing evidence become immutable when its billing record is created. `started_at` is first activation, current bounds identify the last applied period, `cancelled_at` records the latest cancellation request, and `ended_at` is effective termination. A resume clears the scheduled cancellation and its timestamp.

### `billing`

`billing` owns balances, payment attempts, verified payment events, refund requests, refund allocations, and the payment state of each financial obligation. The payment and refund services share the same record and transaction boundary. The confirmation workflows call those services and then apply commercial state changes through `orders` or `subscriptions` and access changes through `library`. `events` owns the inbox and outbox, and `integrations/payment_providers/` owns provider adapters.

#### Billing records

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `BillingRecord` · `billing_record` | `id`; `customer_id uuid` FK `customer`; `channel_id uuid` FK `channel`; `currency_code text` FK `currency`; `order_id uuid?` FK `sales_order`; `subscription_period_id uuid?` FK `subscription_period`; `total_minor bigint`; `status text = unpaid`; `created_at`; `updated_at` | Exactly one source FK is non-null. UQ `order_id`, `subscription_period_id`, and `(id, order_id)`. Total ≥ 0. Status `unpaid`, `partially_paid`, `paid`, `partially_refunded`, `refunded`, `disputed`. CFK `(order_id, customer_id, channel_id, currency_code, total_minor)` → corresponding `sales_order` columns beginning with `id`. The equivalent CFK beginning with `subscription_period_id` targets `subscription_period`. Index `(customer_id, created_at DESC)`. |

`BillingRecord` owns the source link. `SalesOrder.billing_record` and `SubscriptionPeriod.billing_record` are reverse one-to-one relations. Workflows create the source and its billing record in the same transaction. Billing customer, channel, currency, source, and total form an immutable copy of the source obligation. Composite FKs use PostgreSQL `MATCH SIMPLE` so the null source bypasses its own CFK, and the XOR check requires the other source to match. An obligation has many payment attempts. The billing status is a projection of verified financial activity, and the order payment status is updated alongside it. [PostgreSQL foreign keys](https://www.postgresql.org/docs/16/ddl-constraints.html#DDL-CONSTRAINTS-FK)

#### Payment attempts and events

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Payment` · `payment` | `id`; `billing_record_id uuid` FK `billing_record`; `provider text`; `provider_account text`; `provider_payment_id text?`; `idempotency_key text`; `requested_minor bigint`; `status text = pending`; `created_at`; `updated_at` | Requested amount > 0. Currency is inherited from billing. Status `pending`, `requires_action`, `authorized`, `succeeded`, `failed`, `cancelled`. UQ `(provider, provider_account, provider_payment_id)`, `(provider, provider_account, idempotency_key)`, `(id, billing_record_id)`, and `(id, provider, provider_account)`. |
| `PaymentEvent` · `payment_event` | `id`; `payment_id uuid` FK `payment`; `provider text`; `provider_account text`; `provider_event_id text`; `provider_operation_id text`; `kind text`; `amount_minor bigint`; `occurred_at ts`; `recorded_at ts = now` | Kind `authorization`, `capture`, `refund`, `void`, `chargeback`, `chargeback_reversal`, `failure`. Amount ≥ 0, and financial movement kinds `capture`, `refund`, `chargeback`, `chargeback_reversal` require > 0. CFK `(payment_id, provider, provider_account)` → `payment(id, provider, provider_account)`. UQ `(provider, provider_account, kind, provider_operation_id)`. Indexes `(payment_id, occurred_at)` and `(provider, provider_account, provider_event_id)`. |

`provider_event_id` identifies the incoming message. `provider_operation_id` identifies the provider’s canonical financial operation, such as one capture, even if several messages describe it. If the provider sends batches, a single message may yield several distinct operations. Payment events are append-only. Reuse an idempotency key only with the same provider account, billing record, and amount. A failed attempt can be followed by another attempt on the same billing record.

#### Refunds and allocations

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Refund` · `refund` | `id`; `payment_id uuid` FK `payment`; `billing_record_id uuid` FK `billing_record`; `provider_refund_id text?`; `idempotency_key text`; `amount_minor bigint`; `reason text?`; `kind text = commercial`; `revoke_subscription_access bool = false`; `status text = pending`; `created_at`; `completed_at ts?` | Amount > 0. Kind `commercial`, `excess_capture`. Status `pending`, `succeeded`, `failed`, `cancelled`. A terminal outcome requires `completed_at`. An excess-capture refund has `revoke_subscription_access = false`. UQ `idempotency_key`, `(payment_id, provider_refund_id)`, and `(id, billing_record_id)`. CFK `(payment_id, billing_record_id)` → `payment(id, billing_record_id)`. |
| `RefundLine` · `refund_line` | `id`; `refund_id uuid` FK `refund`; `billing_record_id uuid` FK `billing_record`; `order_id uuid` FK `sales_order`; `order_line_id uuid` FK `order_line`; `amount_minor bigint`; `revoke_access bool = false` | Amount > 0. UQ `(refund_id, order_line_id)`. CFKs `(refund_id, billing_record_id)` → `refund(id, billing_record_id)`, `(billing_record_id, order_id)` → `billing_record(id, order_id)`, and `(order_line_id, order_id)` → `order_line(id, order_id)`. Index `(order_line_id, order_id)`. |

A commercial purchase refund allocates its entire amount across lines of the billed order. A commercial subscription refund applies to one billed period through the billing record. Use `revoke_subscription_access` only on that path. Excess-capture refunds compensate duplicate or unwanted captures and carry no item allocation or access action. `billing.services.refunds` validates these paths and the related amount sums under locks.

### `library`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `Entitlement` · `entitlement` | `id`; `customer_id uuid` FK `customer`; `scope text`; `book_id uuid?` FK `book`; `order_line_id uuid?` FK `order_line`; `subscription_id uuid?` FK `subscription`; `status text = pending`; `granted_at ts?`; `expires_at ts?`; `revoked_at ts?`; `revocation_reason text?`; `created_at`; `updated_at` | Scope `book` requires `book_id` and `order_line_id`, with null `subscription_id`. Scope `sitewide` requires `subscription_id` and `expires_at`, with null `book_id` and `order_line_id`. UQ `order_line_id`, `subscription_id`, and `(id, book_id)`. CFKs `(order_line_id, customer_id, book_id)` → `order_line(id, customer_id, book_id)` and `(subscription_id, customer_id)` → `subscription(id, customer_id)`. Status `pending`, `active`, `revoked`. Active requires `granted_at`. `revoked_at` is set exactly for revoked rows. When both dates exist, `expires_at > granted_at`. Indexes `(customer_id, book_id)` for active book grants and `(customer_id, expires_at)` for active sitewide grants. |
| `EntitlementAsset` · `entitlement_asset` | `id`; `entitlement_id uuid` FK `entitlement`; `book_id uuid` FK `book`; `asset_id uuid` FK `digital_asset` | UQ `(entitlement_id, asset_id)`. CFKs `(entitlement_id, book_id)` → `entitlement(id, book_id)` and `(book_id, asset_id)` → `digital_asset(book_id, id)`. The non-null book key can only match a book entitlement. Index `(book_id, asset_id)`. |
| `DownloadGrant` · `download_grant` | `id`; `entitlement_id uuid` FK `entitlement`; `asset_id uuid` FK `digital_asset`; `token_hash text`; `expires_at ts`; `redeemed_at ts?`; `created_at` | UQ `token_hash`, a 64-character lowercase SHA-256 hex string. CFK `(entitlement_id, asset_id)` → `entitlement_asset(entitlement_id, asset_id)`. `expires_at > created_at`. If redeemed, `created_at <= redeemed_at < expires_at`. Index `(entitlement_id, asset_id)`. |

### `reading`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `ReadingProgress` · `reading_progress` | `id`; `customer_id uuid` FK `customer`; `book_id uuid` FK `book`; `asset_id uuid` FK `digital_asset`; `locator json object`; `progress_bps smallint`; `last_read_at ts = now`; `created_at`; `updated_at` | UQ `(customer_id, asset_id)`. Progress 0–10000 basis points. CFK `(book_id, asset_id)` → `digital_asset(book_id, id)`. Index `(customer_id, last_read_at DESC, id DESC)`. |
| `Bookmark` · `bookmark` | `id`; `customer_id uuid` FK `customer`; `book_id uuid` FK `book`; `asset_id uuid` FK `digital_asset`; `locator json object`; `label text?`; `created_at`; `updated_at` | CFK `(book_id, asset_id)` → `digital_asset(book_id, id)`. Index `(customer_id, book_id, created_at DESC)`. |
| `Highlight` · `highlight` | `id`; `customer_id uuid` FK `customer`; `book_id uuid` FK `book`; `asset_id uuid` FK `digital_asset`; `range_locator json object`; `selected_text text?`; `note text?`; `created_at`; `updated_at` | CFK `(book_id, asset_id)` → `digital_asset(book_id, id)`. Index `(customer_id, book_id, created_at DESC)`. |
| `SavedBook` · `saved_book` | `id`; `customer_id uuid` FK `customer`; `book_id uuid` FK `book`; `created_at` | UQ `(customer_id, book_id)`. Index `(customer_id, created_at DESC, id DESC)`. |

### `events`

| Model · table | Columns | Constraints and indexes |
|---|---|---|
| `WebhookInbox` · `webhook_inbox` | `id`; `source text`; `source_account text`; `external_event_id text`; `event_type text`; `payload jsonb`; `received_at ts = now`; `processed_at ts?`; `attempts integer = 0`; `last_error text?` | UQ `(source, source_account, external_event_id)`. Attempts ≥ 0. Partial index `(received_at)` where `processed_at IS NULL`. |
| `OutboxEvent` · `outbox_event` | `id`; `event_type text`; `aggregate_id uuid`; `payload jsonb`; `created_at`; `available_at ts = now`; `published_at ts?`; `attempts integer = 0`; `last_error text?` | Attempts ≥ 0. Partial index `(available_at)` where `published_at IS NULL`. Consumers deduplicate by `id`. |

## Commerce and access relationships

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    CUSTOMER ||--o{ SUBSCRIPTION : holds
    SALES_ORDER ||--|{ ORDER_LINE : contains
    SUBSCRIPTION_PLAN ||--o{ SUBSCRIPTION_PLAN_PRICE : offers
    SUBSCRIPTION_PLAN_PRICE ||--o{ SUBSCRIPTION : prices
    SUBSCRIPTION ||--o{ SUBSCRIPTION_PERIOD : renews_through
    SALES_ORDER o|--o| BILLING_RECORD : bills_purchase
    SUBSCRIPTION_PERIOD o|--o| BILLING_RECORD : bills_period
    BILLING_RECORD ||--o{ PAYMENT : receives
    PAYMENT ||--o{ PAYMENT_EVENT : records
    PAYMENT ||--o{ REFUND : returns
    REFUND ||--o{ REFUND_LINE : allocates
    ORDER_LINE ||--o{ REFUND_LINE : receives
    CUSTOMER ||--o{ ENTITLEMENT : owns
    ORDER_LINE o|--o| ENTITLEMENT : grants_book
    SUBSCRIPTION o|--o| ENTITLEMENT : grants_sitewide
    ENTITLEMENT ||--o{ ENTITLEMENT_ASSET : pins
    DIGITAL_ASSET ||--o{ ENTITLEMENT_ASSET : references
    ENTITLEMENT_ASSET ||--o{ DOWNLOAD_GRANT : authorizes
```

Billing source and entitlement source pairs each obey their own XOR check. The purchase workflow requires at least one order line and one captured asset per book entitlement. It creates the billing record and pending access in the same transaction. The subscription workflow creates one billing record for each period and updates the same sitewide entitlement across successive periods.

## Workflows

### Browse, check out, and fulfil a purchase

1. **Browse.** Show active books with an active channel listing that is published and within its availability window. An ebook offered for purchase has at least one validated active file. A platform-only book has at least one active reader-compatible file. Use the listing’s current price. Surface eligibility and access separately in the API.
2. **Build the cart.** Require an authenticated, active checkout owner and an open, unexpired checkout. Add each book once in that channel. Validate billing input and create a server-side quote. Recheck availability, active assets, price, and tax evidence before placing the order. If a quote changes, return the updated quote for confirmation.
3. **Place the order.** Lock the customer, checkout, and relevant catalog rows, or use an equivalent serialization strategy. Return the existing order for a completed checkout retry. Check for a usable purchase entitlement or a competing pending order for each book. A sitewide entitlement still permits **Buy to keep**. Within one transaction, snapshot order and line data, create billing, create pending book entitlements and their active-asset links, and mark the checkout completed. Use the unique checkout FK to recover an existing order. Release the pending-purchase guard when the order settles or is cancelled.
4. **Collect and confirm.** Create an idempotent payment attempt on the billing record and let the provider handle any customer authentication. On verified settlement, atomically complete the order, set first `paid_at`, activate its pending grants, and write an outbox message. A zero-total order settles and grants access during placement. For cancellation before settlement, revoke pending grants and close or reconcile outstanding payment attempts. A late capture on a cancelled order goes through reconciliation and compensation while the order stays cancelled.

### Start and renew a subscription

1. **Start.** Lock the customer and recover an existing subscription for the same start idempotency key, including after it ends. Reuse a key only for the original request. For a new start, resolve an active price, plan, and channel, process stale memberships, and return a conflict if another membership is open in the channel. Create a pending membership, quoted first period, its billing record, and one pending sitewide entitlement with `expires_at` set to the proposed period end. Route collection through the shared billing flow. A verified zero-total quote settles without a payment row.
2. **Apply the first period.** Under the subscription lock, mark the period `paid` after settlement. Apply it only within `[period_start, period_end)`, after confirming the membership can accept it. Set `activated_at` once, set the current period bounds, make the subscription active, and set `started_at` at first activation. Activate the sitewide grant from the application time through the period end. An already-ended unsettled window cannot be used to activate access. Reconcile captures that arrive after it can be used.
3. **Renew.** A worker schedules the next contiguous calendar window from the subscription’s original anchor and chosen interval. Clamp the anchor day only for a month that lacks it, then return to the original day for subsequent windows. Snapshot the billing inputs and current tax computation for the period, persist its bill, and initiate collection at the period boundary. Settle a zero-total renewal at the boundary without a payment attempt. Use the unique period start, one billing record per period, stable payment attempt keys, and the subscription lock to serialize retries. The provider adapter uses a provider-held recurring mandate or maps a provider-managed renewal to the same canonical period through `provider_subscription_id`. One integration controls collection for a membership.
4. **Apply a renewal.** On verified settlement, apply the next eligible period once under the subscription lock. An event funded early can be recorded and applied at the boundary by the worker. Confirm the period is the next window after the last applied period and that the operation advances coverage. Extend the existing grant’s `expires_at` to the new end. Keep the grant start for uninterrupted coverage and use the application time as the grant start after a lapse. Replayed and out-of-order events can update their own financial records without moving the membership backward or adding time twice. Make period application, subscription and entitlement updates, and outbox insertion atomic.
5. **Handle failure.** A failed renewal leaves the original expiry in force. Mark the membership `past_due` after the paid window ends if the next period is still collectible. Keep retrying against that period’s billing record under the same quoted bounds. A settled retry can restore access for the remainder of that period. Close unpaid attempts and expire the membership once the retriable window ends. For the initial unpaid window, expire the pending membership when its quote expires. Library checks expiry on every request, including during worker delays.
6. **Cancel or resume.** Under the same subscription lock, record a cancellation request with `cancel_at_period_end = true`. Keep funded access until the current period ends. Pause future collection and activation while the flag is set. If renewal activation wins the lock, the new funded end is the cancellation boundary. Finalization sets `cancelled` and `ended_at` at the effective end, sets `voided_at` on unactivated periods, and sets their status to `void` if unpaid. A pending or past-due membership with no funded time remaining can be cancelled immediately. Coordinate provider scheduling and late capture compensation through the outbox. Resume an active membership before its scheduled end by clearing the flag and reusing any eligible staged renewal. A customer with an ended membership starts a new one.

A successful subscription refund that revokes access terminates the membership if it targets the current funded period. For a funded future period, set `voided_at`, keep its historical `paid` status, and schedule termination at the end of the current coverage, or terminate immediately if coverage has ended. This refund-imposed termination cannot be resumed. A refund on an older period leaves later funded coverage in force. Each new membership has its own entitlement.

### Confirm payments and publish events

1. Persist the local attempt and its durable provider command before making a network call. The command and adapter use the same stable provider idempotency key on retries. Persist verified incoming webhooks in the inbox before replying successfully to the provider. Validate the signature, account, payment identity, amount, and currency against provider evidence and the local billing record. A customer-side return supplies navigation state only.
2. Process inbox entries with retryable workers through `workflows/payment_confirmation.py` and `workflows/refund_confirmation.py`. Acquire locks consistently from the source order or subscription and period, through the billing record, payment or refund, and finally affected entitlements. For a payload that affects several obligations, process each canonical operation idempotently and mark the inbox entry processed when all have succeeded. Billing inserts each confirmed canonical payment event once. Reconcile unknown or out-of-order operations with the provider before applying effects and keep the inbox entry retryable when required evidence is missing.
3. Use canonical captures minus confirmed refunds and net chargebacks as the cash evidence. Authorizations and failures have no captured value. Match dispute reversals to their disputes, and track duplicate and unwanted captures separately from funds applied to a purchase or period. Apply initial access at the amount due only when verified applicable funds cover the obligation, or the amount due is zero. Derive billing status from applied captures, refunds, and open disputes. For example, a settled obligation with an ordinary partial refund becomes `partially_refunded` while fulfilment stays complete. Refund rows track reservations and confirmed outcomes, and the amount of a confirmed refund enters the cash calculation once through its payment event.
4. Write each domain event or provider command to the outbox in the same transaction as the underlying state change. Publish and retry after commit. Mark successful delivery and make downstream handlers idempotent by event ID. Treat delivery as at least once. Record failures with redacted diagnostics and use reconciliation for ambiguous provider responses. Keep raw payment payloads and billing evidence within privileged, retention-limited storage.

### Refunds and disputes

1. An authorized staff operation identifies a billing record and the captured payment to refund, states the amount and reason, and supplies a stable idempotency key. `billing.services.refunds` reserves capacity under a billing and payment lock. Pending plus succeeded refunds cannot exceed captured, refundable funds for that payment after accounting for confirmed disputes. Reuse the local refund for a matching retry. Release the reservation on confirmed failure or cancellation.
2. For a commercial book refund, allocate the full refund across lines of that order. The sum of pending and succeeded allocations on each line cannot exceed the original line total. Store the explicit `revoke_access` choice on each affected line. For a commercial period refund, record the policy in `revoke_subscription_access`. Record excess-capture compensation with `kind = excess_capture` so it has neither purchase-line allocations nor entitlement effects.
3. Send the provider refund using the stored key and confirm it through the canonical payment-event pipeline. Match its amount and identity to the request. Record the successful refund, update billing, and apply the access policy in the same transaction. Revoke only the book entitlements identified by successful allocated lines. For subscription revocation, apply the period rules above to the sitewide entitlement. Either source can continue independently when the other is revoked. A partial price adjustment can preserve access. If the provider initiates a refund independently, reconcile it to an internal refund and allocation before applying any access policy.
4. On a verified chargeback, mark the affected bill disputed and suspend access granted by that source if the dispute removes its qualifying coverage. For a purchase with no line-level allocation, apply the dispute to the order’s grants. For a subscription, apply it only if the disputed period provides current coverage and hold new activation until the dispute is resolved or the membership is closed. Record the dispute and prior grant state in the outbox audit event. A verified reversal can restore an in-window grant that was suspended solely for that dispute after rechecking verified funds, refund decisions, expiry, and other revocations. Pending, cancelled, or expired coverage still follows its own lifecycle. Keep the financial history for all outcomes.

### Authorize reading and downloads

- **Resolve access for an active customer.** An active entitlement covers the current instant when `granted_at <= now` and `expires_at` is null or `now < expires_at`. Capture `now` once per decision. An exact book source covers only its `entitlement_asset` files, including retired versions. Prefer that source when the requested asset is covered by both grants. For the sitewide branch, require a live grant for the requested channel, an active channel, a published listing within its availability window, an active book with `subscription_eligible = true`, and a current reader-compatible asset belonging to that book. The channel comes from the entitlement's subscription. The library uses the grant’s status and dates as its access authority.
- **Return permissions per asset.** EPUB and PDF can open in the protected reader when authorized. A purchased asset can be downloaded when the current policy is `downloadable`, including ZIP. Subscription access permits protected reading. If a customer owns an older edition file and has subscription access to a newer file, evaluate each asset against its own evidence. At book level, `canRead` and `canDownload` summarize the permitted files. Access expiry and source on asset fields describe that asset’s selected grant.
- **Serve the protected reader.** Issue a short-lived reader session for the authorized customer, book, asset, and channel. Authenticate delivery requests and recheck account and asset access on the server, including range or chapter requests. Cap the session at the entitlement expiry. Stream from private object storage or use an equivalent protected delivery path that keeps storage coordinates private. The reader policy is an access control decision. DRM and file encryption are separate concerns.
- **Issue and redeem a download token.** Require a valid purchase entitlement and downloadable policy. Generate a cryptographically random token and persist its SHA-256 hash. Return the raw token once to the owner. On redemption, lock the entitlement before the grant, verify the owner, expiry, unused status, asset membership, and current policy, and atomically consume the token. Return a short-lived signed URL after commit. Serialize access revocation against redemption through the entitlement lock. Previously issued storage URLs can remain usable until their short expiry. An issued URL records redemption and authorization.
- **List My Library.** Group active purchase entitlements by book and include their permitted formats. Show saved books and continue-reading entries from `reading`, with current access decisions and unlock actions where applicable. Show a paginated subscription catalog as a separate view backed by eligible listings in the membership’s channel. A subscription adds one grant and no per-book library rows.

### Store reading activity and moderate reviews

- Key progress and annotations to an immutable asset version and the signed-in customer. For EPUB use a validated EPUB CFI or an equivalent versioned reader locator. For PDF use a validated page and, where needed, normalized coordinates. Each highlight stores a range for the same asset. Derive the customer from the session and use server time for `last_read_at`. Use an atomic upsert for progress and a unique-key upsert for saves. Keep locators scoped to their original asset. Continue reading uses the latest permitted progress entry for a book and offers an explicit restart when its last-read asset is no longer available.
- Require current reader access to create or update locations and annotations. The owner can list and delete their existing records after access ends. A save can target a visible book without a purchase or active subscription. Keep progress, saved books, and annotations when a customer loses access. The next eligible session can resume a matching asset version.
- An authenticated customer can rate an ebook edition once across channels, with optional title and body. New and edited reviews go to `pending`. Only authorized staff can publish or reject. Public pages, counts, and averages include published reviews. Rating-only reviews contribute to the aggregate.

## GraphQL API

The operations below form the application API. IDs are opaque at the boundary. Use cursor pagination on collection queries. Resolve viewer-specific access through the library and batch related lookups for list pages. `billing/graphql/` exposes `paymentStart` and `refundCreate` through the billing services. Webhook verification and token redemption use dedicated HTTP endpoints.

| Operation | Contract |
|---|---|
| `books(channel, search, subscriptionEligible, first, after)` | Active and published channel catalog, with an optional filter for subscription-eligible books. |
| `book(slug, channel)` | Book detail, contributors with optional author `about` text, publisher with optional `logoUrl`, channel price, published review summary, subscription eligibility, and current viewer access. |
| `bookReviews(bookId, first, after)` | Published reviews with ratings and optional text. |
| `bookReviewSubmit(bookId, rating, title, body)` | Create or update the viewer’s review and return it to pending moderation. |
| `myLibrary(first, after)` | Viewer’s active purchased books and permitted assets, one entry per book. |
| `myOrders(first, after)` | Viewer’s order history including commercial and payment state. |
| `checkout(id)` | Viewer’s checkout and current quote, including its version and currency. |
| `checkoutCreate(channel)` · `checkoutAddBook(checkoutId, bookId)` · `checkoutRemoveBook(checkoutId, bookId)` · `checkoutSetBillingDetails(checkoutId, details)` | Create and edit the viewer’s open checkout. |
| `checkoutComplete(checkoutId, quoteVersion)` | Reprice, check the accepted quote, and atomically create or recover an order and its billing record. |
| `paymentStart(billingRecordId, provider, idempotencyKey)` | Start or recover a viewer-owned order or initial subscription payment, or return current settlement state. Uses the server-calculated amount. The renewal workflow controls recurring attempts. |
| `subscriptionPlans(channel)` | Active sitewide plans and current prices in the channel currency. |
| `mySubscription(channel)` · `mySubscriptionHistory(channel, first, after)` | Current membership and the viewer’s membership and period history in that channel. |
| `subscriptionStart(planPriceId, billingDetails, idempotencyKey)` | Quote and create or recover a pending membership, first period, and bill. Prepare the initial payment flow. |
| `subscriptionCancel(subscriptionId)` · `subscriptionResume(subscriptionId)` | Set or clear end-of-period cancellation for the viewer’s membership. |
| `readerSession(bookId, assetId, channel)` | Short-lived, scoped authorization to open a file through the protected reader. |
| `downloadRequest(entitlementId, assetId)` | Owner-only, one-time token for a downloadable purchased asset. |
| `continueReading(channel, first, after)` · `mySavedBooks(channel, first, after)` | Viewer’s reading and saved lists with current access indicators. |
| `myBookmarks(bookId, first, after)` · `myHighlights(bookId, first, after)` | Viewer’s annotations with their asset-version IDs. |
| `readingProgressSet(assetId, channel, locator, progressBps)` · `bookmarkCreate(assetId, channel, locator, label)` · `bookmarkDelete(id)` | Viewer’s progress and bookmark operations. |
| `highlightCreate(assetId, channel, rangeLocator, selectedText, note)` · `highlightUpdate(id, channel, note)` · `highlightDelete(id)` · `saveBook(bookId, channel)` · `unsaveBook(bookId)` | Viewer’s highlight and saved-book operations. |
| `refundCreate(billingRecordId, paymentId, amountMinor, reason, lines, revokeSubscriptionAccess, idempotencyKey)` | Staff-only refund creation. Requires line allocations on commercial purchase refunds. |

`checkoutComplete` uses a server-generated quote version derived from current checkout inputs, prices, and tax results, with a fresh quote on mismatch. Derive provider routing, amounts, and currency from validated server-side records. Resolve the viewer’s payment and access state from those records. Keep object keys, token hashes, internal provider payloads, provider credentials, and other customers’ information private.

On `book.access`, expose `isPurchased`, `includedInSubscription`, `canRead`, `canDownload`, `source`, and `expiresAt`. `isPurchased` is current book-grant status. `includedInSubscription` describes the active eligible catalog listing in the requested channel. `source` is the preferred available entitlement for the default authorized reader asset, or the purchase source for a download-only book. `expiresAt` belongs to that selected grant. Return per-asset `source`, expiry, and permissions for reader and download actions. An authenticated purchaser can also reach a withdrawn listing through My Library and its protected delivery operations.

## Django migrations

Use Django 5.2 and PostgreSQL 16+ as the implementation baseline. Keep ORM models and migrations in each app. Use explicit `Meta.db_table` names from the table definitions and a consistent PostgreSQL schema on all Django connections. For a fresh installation, use the normal Django schema on the configured search path. Create new databases with `python manage.py migrate`. The project tree has no `database/` folder or manually run initial schema file.

### Migration ownership and ordering

| Owner | Migration responsibility |
|---|---|
| `accounts`, `catalog`, `events` | Base tables, functional indexes, and their `updated_at` triggers where specified. `catalog` adds nullable `publisher.logo_url`, with existing publishers set to `NULL`. |
| `channels`, `reviews` | Channel pricing and listings depend on `catalog`. Reviews depend on `catalog` and `accounts`. |
| `checkout`, `orders` | Checkout depends on `accounts` and `channels`. Orders depend on checkout. Add channel and owner matching constraints once the target unique keys exist. Create and own the PostgreSQL order-number sequence in an orders migration. Allocate the number with `nextval` inside the order service. Sequence gaps are allowed. |
| `subscriptions` | Depends on accounts and channels. Install `btree_gist` before adding the period exclusion constraint. Persist the price and period checks and partial unique indexes in this app. |
| `billing` | Depends on accounts, channels, orders, and subscriptions. Create `billing_record` before `payment`, then create `payment_event` and `refund`, followed by `refund_line`. Add the source snapshot, provider account, payment-to-refund, and order-allocation composite FKs in billing migrations after the referenced unique keys exist. |
| `library`, `reading` | Library depends on orders, subscriptions, accounts, and catalog. Reading depends on accounts and catalog at the schema level and calls library for write authorization. Add the owner, book, and asset matching CFKs in the referencing app. |

- Use Django fields, `CheckConstraint`, `UniqueConstraint`, `Index`, `GinIndex`, and PostgreSQL `ExclusionConstraint` where they express the schema. For period overlap, add `BtreeGistExtension` before the GiST constraint with equality on `subscription_id` and overlap on the half-open `tstzrange` expression. Keep the catalog search query aligned with its GIN index expression. [Django PostgreSQL constraints](https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/constraints/) · [Django PostgreSQL migration operations](https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/operations/#btreegistextension)
- Use named, reversible `RunSQL` migrations for composite FKs, database-managed `updated_at` triggers, and the order sequence. Declare dependencies on the migrations that create the referenced tables and exact unique tuples. Model ordinary ORM relations with `ForeignKey` or `OneToOneField` and add the multi-column guarantees in the migration. Use `SeparateDatabaseAndState` if a custom database operation also changes the schema that Django’s migration state represents. [Django migration operations](https://docs.djangoproject.com/en/5.2/ref/migration-operations/)
- Enforce guarantees that span multiple rows in transactional services. These include financial sums, refund reservations, state transitions, paid access, canonical provider identities, and category cycles. Protect immutable snapshots and append-only events with database write privileges or migration-managed triggers. Route staff changes through the same services. [PostgreSQL check and foreign key constraints](https://www.postgresql.org/docs/16/ddl-constraints.html)
- Commit generated and custom migrations together. During implementation, use `python manage.py makemigrations --check --dry-run` to detect model drift and `python manage.py migrate --plan` to inspect dependencies. Validate against PostgreSQL with a fresh database and, where applicable, a copy of the legacy database. [Django migration workflow](https://docs.djangoproject.com/en/5.2/topics/migrations/)

### If the original SQL has already been applied

Use a staged Django migration and data-copy path. The original script created tables in `bookstore`. Rehearse on a backup, identify the source schema explicitly, and create the Django-managed target in a separate schema or database. Preserve existing business IDs and order numbers. Use historical models or versioned migration SQL for the data transfer.

1. Copy currencies, customers, catalog, channel, review, checkout, and order rows in FK order. Backfill `subscription_eligible` to `false` until staff opt books in. Give the five former composite-PK tables UUID keys while retaining their original unique tuples. Backfill `order_line.customer_id` from its order. Advance the order-number sequence beyond the imported maximum.
2. Create one billing record per existing order using its customer, channel, currency, total, and reconciled financial status. Repoint existing payments and refunds through that record. Backfill `refund_line.billing_record_id` from its refund and keep the order-line allocation. Retain provider event IDs and map confirmed events to canonical operation IDs. Reconcile ambiguous legacy events before declaring them eligible for automated replay.
3. Convert old entitlements to `scope = book` and backfill `customer_id` via the order line’s order. Preserve entitlement IDs, dates, revocation history, asset links, and download grant state. Validate older timestamp and financial rows before tightening checks such as refund completion and token redemption times. Reconcile outbox and inbox delivery state so cutover preserves unfinished work and deduplication.
4. Verify source and target counts, financial totals per currency and obligation, grant scope and file-version parity, and composite references. Quiesce legacy writes and workers for the final copy or replay, then switch traffic to the Django-managed database. Rehearse rollback and preserve the source until the new deployment has been verified.

### Implementation acceptance checks

| Area | What to verify |
|---|---|
| Constraints | Cross-customer billing and grant references fail. Wrong-channel checkout lines, overlapping periods, wrong-book assets, a second billing source, and subscription refund-line allocations fail. |
| Purchases | Checkout completion can be retried. Free orders settle immediately. Duplicate captures do not duplicate grants. A retired purchased EPUB or PDF remains readable, and a change to platform-only blocks future download grants. |
| Subscriptions | Renewal advances the same entitlement once. Window boundaries, late settlement, failed retries, and cancellation races obey funded dates. An expired subscriber can still read a purchased book. A book published after subscription activation becomes available when eligible. |
| Refunds and delivery | Concurrent refunds cannot overdraw payment or line capacity. Revocations take effect only after confirmation and affect the intended source. Retried webhook delivery does not replay financial effects. A download token can be consumed at most once. |
| Reader data and reviews | Reading and annotations use the correct asset version and owner. Progress survives subscription expiry. Review uniqueness, moderation, and published-only aggregates apply across channels. |

## Source notes

- `digital-bookstore-guide.md` supplied the original purchase rules, access policies, GraphQL operations, and review behavior. `digital-bookstore.sql` supplied the original 25 tables and their database constraints.
- *Django Architecture Design* supplied the app boundaries, subscription lifecycle, shared billing, and unified entitlement design.
- The original architecture drew on Saleor’s digital product and asset delivery concepts. [Saleor digital products recipe](https://docs.saleor.io/recipes/digital-products)
