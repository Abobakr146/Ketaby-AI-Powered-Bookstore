"""Tests for reader entitlements, tickets, GraphQL, and range delivery."""

import hashlib
import io
import json
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Book, DigitalAsset
from apps.graphql.api import schema
from apps.library.models import Entitlement, EntitlementAsset
from apps.library.reader import (
    RangeNotSatisfiable,
    ReaderAccessDenied,
    issue_reader_ticket,
    parse_range_header,
    verify_reader_ticket,
)
from apps.library.services.access import can_read_asset, select_reader_asset
from apps.library.services.entitlements import (
    activate_pending_for_order,
    grant_for_order,
    revoke_entitlement,
)
from apps.orders.models import Order, OrderItem
from apps.orders.services import transition_order
from apps.reading.models import Bookmark, ReadingProgress


def make_user(username="reader", **kwargs):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="secret12345",
        **kwargs,
    )


def make_book(
    title="Test Book", *, stock=10, status="published", price="20.00", format="paperback"
):
    return Book.objects.create(
        title=title,
        stock=stock,
        status=status,
        price=Decimal(price),
        format=format,
    )


def make_asset(book, *, key=None, active=True, position=0, version_label=None):
    key = key or f"{book.slug or book.pk}.pdf"
    return DigitalAsset.objects.create(
        book=book,
        storage_bucket="test-bucket",
        storage_key=key,
        file_name=f"{book.slug or 'book'}.pdf",
        format=DigitalAsset.Format.PDF,
        mime_type="application/pdf",
        size_bytes=100,
        sha256=hashlib.sha256(key.encode()).hexdigest(),
        version_label=version_label or f"v-{position}",
        is_active=active,
        position=position,
    )


def make_order(user=None, *, status=Order.Status.PLACED):
    return Order.objects.create(
        user=user,
        email=(user.email if user else "guest@example.com"),
        first_name="Ada",
        last_name="Lovelace",
        street="1 Book St",
        city="Cairo",
        postal_code="12345",
        subtotal=Decimal("20.00"),
        total_price=Decimal("20.00"),
        status=status,
    )


CREATE_ORDER = """
mutation ($email: String!, $items: [OrderItemInput!]!) {
  createOrder(
    email: $email, firstName: "Ada", lastName: "Lovelace",
    street: "1 Book St", city: "Cairo", postalCode: "12345",
    items: $items
  ) {
    order { id status itemCount }
  }
}
"""

READER_ACCESS_FIELDS = """
  id title metaData
  readerAccess { canRead canDownload hasPdf progressPage progressBps }
"""

READER_SESSION = """
mutation ($bookId: UUID!, $assetId: UUID) {
  readerSession(bookId: $bookId, assetId: $assetId) {
    ticket expiresAt
    book { id title slug }
    asset { id format versionLabel sizeBytes mimeType }
    permissions { canRead canDownload }
    progress { assetId page offsetRatio progressBps lastReadAt }
    bookmarks { id assetId page offsetRatio label createdAt }
  }
}
"""

SET_PROGRESS = """
mutation ($assetId: UUID!, $locator: ReaderLocatorInput!, $progressBps: Int!) {
  readingProgressSet(assetId: $assetId, locator: $locator, progressBps: $progressBps) {
    progress { assetId page offsetRatio progressBps lastReadAt }
  }
}
"""


def run_graphql(query, variables=None, user=None):
    return schema.execute(
        query, variables=variables or {}, context=SimpleNamespace(user=user)
    )


class EntitlementLifecycleTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.book = make_book()
        self.asset = make_asset(self.book)

    def _create_order(self, user, items=None):
        items = items or [{"bookId": str(self.book.id), "quantity": 1}]
        return run_graphql(
            CREATE_ORDER,
            {"email": "buyer@example.com", "items": items},
            user=user,
        )

    def test_guest_order_with_reader_asset_is_rejected(self):
        result = self._create_order(None)
        self.assertIsNotNone(result.errors)
        self.assertIn("Sign in to purchase digital books", result.errors[0].message)
        self.assertEqual(Order.objects.count(), 0)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 10)

    def test_physical_only_guest_order_still_works(self):
        physical = make_book("Physical only")
        result = self._create_order(
            None, [{"bookId": str(physical.id), "quantity": 1}]
        )
        self.assertIsNone(result.errors)
        self.assertEqual(Order.objects.count(), 1)

    def test_signed_in_order_grants_active_entitlement_and_captures_asset(self):
        result = self._create_order(self.user)
        self.assertIsNone(result.errors, result.errors)
        order = Order.objects.get()
        self.assertEqual(order.user, self.user)

        entitlement = Entitlement.objects.get(order_item__order=order)
        self.assertEqual(entitlement.user, self.user)
        self.assertEqual(entitlement.status, Entitlement.Status.ACTIVE)
        self.assertIsNotNone(entitlement.granted_at)
        self.assertTrue(
            EntitlementAsset.objects.filter(
                entitlement=entitlement, asset=self.asset, book=self.book
            ).exists()
        )
        self.assertEqual(can_read_asset(self.user, self.asset), entitlement)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 9)

    def test_grant_is_idempotent(self):
        self._create_order(self.user)
        order = Order.objects.get()
        self.assertEqual(grant_for_order(order), [])
        self.assertEqual(Entitlement.objects.count(), 1)

    def test_new_active_asset_is_not_retroactively_included(self):
        self._create_order(self.user)
        entitlement = Entitlement.objects.get()
        newer = make_asset(self.book, key="newer.pdf", position=1)
        self.assertIsNone(can_read_asset(self.user, newer))
        # Default selection still opens the captured original asset.
        ent, asset = select_reader_asset(self.user, self.book)
        self.assertEqual(ent, entitlement)
        self.assertEqual(asset, self.asset)

    def test_cancel_revokes_entitlement_once_and_restores_stock(self):
        self._create_order(self.user)
        order = Order.objects.get()
        transition_order(order, Order.Status.CANCELLED, reason="Customer changed mind")
        entitlement = Entitlement.objects.get()
        self.assertEqual(entitlement.status, Entitlement.Status.REVOKED)
        self.assertIsNotNone(entitlement.revoked_at)
        self.assertEqual(entitlement.revocation_reason, "Customer changed mind")
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 10)

    def test_explicit_revocation_is_preserved_by_later_cancel(self):
        self._create_order(self.user)
        order = Order.objects.get()
        entitlement = Entitlement.objects.get()
        revoke_entitlement(entitlement, "Rights withdrawal")
        transition_order(order, Order.Status.CANCELLED)
        entitlement.refresh_from_db()
        self.assertEqual(entitlement.revocation_reason, "Rights withdrawal")

    def test_pending_order_activates_on_placed(self):
        order = make_order(self.user, status=Order.Status.PENDING)
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        granted = grant_for_order(order)
        self.assertEqual(len(granted), 1)
        self.assertEqual(granted[0].status, Entitlement.Status.PENDING)
        self.assertIsNone(granted[0].granted_at)
        self.assertEqual(can_read_asset(self.user, self.asset), None)

        transition_order(order, Order.Status.PLACED)
        granted[0].refresh_from_db()
        self.assertEqual(granted[0].status, Entitlement.Status.ACTIVE)
        self.assertEqual(can_read_asset(self.user, self.asset), granted[0])

    def test_pending_cancel_revokes_pending_entitlement(self):
        order = make_order(self.user, status=Order.Status.PENDING)
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        entitlement = grant_for_order(order)[0]
        transition_order(order, Order.Status.CANCELLED)
        entitlement.refresh_from_db()
        self.assertEqual(entitlement.status, Entitlement.Status.REVOKED)
        self.assertIsNotNone(entitlement.revoked_at)

    def test_unpublished_book_and_retired_asset_stay_readable(self):
        self._create_order(self.user)
        entitlement = Entitlement.objects.get()
        self.book.status = "unpublished"
        self.book.save(update_fields=["status"])
        self.asset.is_active = False
        self.asset.save(update_fields=["is_active"])
        self.assertEqual(can_read_asset(self.user, self.asset), entitlement)

    def test_backfill_command_is_idempotent(self):
        order = make_order(self.user, status=Order.Status.FULFILLED)
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        guest_order = make_order(None, status=Order.Status.PLACED)
        OrderItem.objects.create(
            order=guest_order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        call_command("backfill_pdf_reader", "--skip-assets", verbosity=0)
        self.assertEqual(Entitlement.objects.count(), 1)
        call_command("backfill_pdf_reader", "--skip-assets", verbosity=0)
        self.assertEqual(Entitlement.objects.count(), 1)
        entitlement = Entitlement.objects.get()
        self.assertEqual(entitlement.user, self.user)
        self.assertEqual(entitlement.status, Entitlement.Status.ACTIVE)

    def test_expired_entitlement_is_not_readable(self):
        entitlement = Entitlement.objects.create(
            user=self.user,
            book=self.book,
            status=Entitlement.Status.ACTIVE,
            granted_at=timezone.now() - timedelta(days=2),
            expires_at=timezone.now() - timedelta(days=1),
        )
        EntitlementAsset.objects.create(
            entitlement=entitlement, asset=self.asset, book=self.book
        )
        self.assertIsNone(can_read_asset(self.user, self.asset))


class EbookPurchaseLibraryTests(TestCase):
    """Ebooks are the primary purchase: signed-in orders always reach the library."""

    def setUp(self):
        self.user = make_user()
        self.book = make_book(
            "Ebook without file", stock=0, price="150.00", format="ebook"
        )

    def _create_order(self, *, quantity=1, user=None, email="buyer@example.com"):
        return run_graphql(
            CREATE_ORDER,
            {
                "email": email,
                "items": [{"bookId": str(self.book.id), "quantity": quantity}],
            },
            user=user,
        )

    def test_guest_cannot_buy_ebook_even_without_asset(self):
        result = self._create_order(quantity=1)
        self.assertIsNotNone(result.errors)
        self.assertIn("Sign in to purchase digital books", result.errors[0].message)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Entitlement.objects.count(), 0)

    def test_ebook_purchase_ignores_stock_and_quantity_and_creates_entitlement(self):
        result = self._create_order(quantity=5, user=self.user)
        self.assertIsNone(result.errors, result.errors)
        order = Order.objects.get()
        item = order.items.get()
        self.assertEqual(item.quantity, 1)  # one personal licence per book
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 0)  # ebooks are not stock-limited

        entitlement = Entitlement.objects.get(order_item=item)
        self.assertEqual(entitlement.user, self.user)
        self.assertEqual(entitlement.status, Entitlement.Status.ACTIVE)
        self.assertIsNotNone(entitlement.granted_at)
        self.assertFalse(entitlement.assets.exists())

        library = run_graphql(
            """
            query {
              myLibrary {
                assetId
                book { id title }
                progress { page progressBps }
              }
            }
            """,
            user=self.user,
        )
        self.assertIsNone(library.errors, library.errors)
        entries = library.data["myLibrary"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["book"]["id"], str(self.book.id))
        self.assertIsNone(entries[0]["assetId"])
        self.assertIsNone(entries[0]["progress"])

        access = run_graphql(
            "query ($id: UUID!) { book(id: $id) { readerAccess { owned canRead hasPdf } } }",
            {"id": str(self.book.id)},
            user=self.user,
        )
        self.assertIsNone(access.errors, access.errors)
        self.assertEqual(
            access.data["book"]["readerAccess"],
            {"owned": True, "canRead": False, "hasPdf": False},
        )

    def test_registering_asset_later_links_existing_purchase_and_unlocks_reader(self):
        self._create_order(user=self.user)
        pdf_bytes = b"%PDF-1.7\n" + b"x" * 128
        client = SimpleNamespace(
            bucket_name="test-bucket",
            open_download=lambda *args, **kwargs: io.BytesIO(pdf_bytes),
        )
        from apps.catalog.services.assets import register_pdf_asset

        asset, created = register_pdf_asset(self.book, "late/ebook.pdf", client)
        self.assertTrue(created)
        entitlement = Entitlement.objects.get()
        self.assertTrue(
            EntitlementAsset.objects.filter(
                entitlement=entitlement, asset=asset, book=self.book
            ).exists()
        )
        self.assertEqual(can_read_asset(self.user, asset), entitlement)

        library = run_graphql(
            "query { myLibrary { assetId book { id } } }", user=self.user
        )
        self.assertEqual(library.data["myLibrary"][0]["assetId"], str(asset.id))
        session = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertIsNone(session.errors, session.errors)
        self.assertEqual(session.data["readerSession"]["asset"]["id"], str(asset.id))

    def test_cancelling_ebook_order_revokes_library_access(self):
        self._create_order(user=self.user)
        order = Order.objects.get()
        transition_order(order, Order.Status.CANCELLED)
        entitlement = Entitlement.objects.get()
        self.assertEqual(entitlement.status, Entitlement.Status.REVOKED)
        library = run_graphql("query { myLibrary { book { id } } }", user=self.user)
        self.assertEqual(library.data["myLibrary"], [])
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 0)  # ebooks never reserved/restored stock

    def test_ebook_order_with_existing_asset_grants_read_access(self):
        asset = make_asset(self.book)
        # Clear the asset-backed requirement: make the book an ebook with an
        # existing PDF and verify the purchase links it directly.
        self.book.stock = 0
        self.book.save(update_fields=["stock"])
        result = self._create_order(user=self.user)
        self.assertIsNone(result.errors, result.errors)
        self.assertEqual(can_read_asset(self.user, asset), Entitlement.objects.get())
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 0)


class ReaderGraphQLTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.other = make_user("other")
        self.book = make_book()
        self.asset = make_asset(self.book)
        self.book.meta_data = {
            "closer_look": "Public blurb",
            "b2_pdf_file": "secret.pdf",
            "b2_pdf_url": "https://b2.example/secret.pdf",
            "pdf_url": "/api/b2/slug/download/",
        }
        self.book.save(update_fields=["meta_data"])
        order = make_order(self.user)
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        self.entitlement = grant_for_order(order)[0]

    def test_session_denied_for_guest_and_non_owner(self):
        guest = run_graphql(READER_SESSION, {"bookId": str(self.book.id)})
        self.assertIsNotNone(guest.errors)
        self.assertEqual(guest.errors[0].extensions["code"], "UNAUTHENTICATED")

        foreign = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.other
        )
        self.assertIsNotNone(foreign.errors)
        self.assertEqual(
            foreign.errors[0].extensions["code"], "READER_ACCESS_DENIED"
        )

    def test_session_returns_ticket_and_flat_payload(self):
        result = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertIsNone(result.errors, result.errors)
        payload = result.data["readerSession"]
        self.assertTrue(payload["ticket"])
        self.assertEqual(payload["book"]["title"], self.book.title)
        self.assertEqual(payload["asset"]["id"], str(self.asset.id))
        self.assertEqual(payload["asset"]["format"], "pdf")
        self.assertEqual(payload["asset"]["mimeType"], "application/pdf")
        self.assertTrue(payload["permissions"]["canRead"])
        self.assertFalse(payload["permissions"]["canDownload"])
        self.assertIsNone(payload["progress"])
        self.assertEqual(payload["bookmarks"], [])
        verified = verify_reader_ticket(payload["ticket"])
        self.assertEqual(verified["sub"], str(self.user.id))
        self.assertEqual(verified["asset"], str(self.asset.id))

    def test_unpublished_book_still_opens_for_owner(self):
        self.book.status = "unpublished"
        self.book.save(update_fields=["status"])
        result = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertIsNone(result.errors, result.errors)
        self.assertEqual(result.data["readerSession"]["book"]["id"], str(self.book.id))

    def test_requested_asset_must_be_permitted(self):
        other_asset = make_asset(self.book, key="other.pdf", position=1)
        result = run_graphql(
            READER_SESSION,
            {"bookId": str(self.book.id), "assetId": str(other_asset.id)},
            user=self.user,
        )
        self.assertIsNotNone(result.errors)
        self.assertEqual(
            result.errors[0].extensions["code"], "READER_ACCESS_DENIED"
        )

    def test_explicit_permitted_asset_opens_that_version(self):
        result = run_graphql(
            READER_SESSION,
            {"bookId": str(self.book.id), "assetId": str(self.asset.id)},
            user=self.user,
        )
        self.assertIsNone(result.errors, result.errors)
        self.assertEqual(
            result.data["readerSession"]["asset"]["id"], str(self.asset.id)
        )

    def test_progress_mutation_upserts_and_validates(self):
        saved = run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 4, "offsetRatio": 0.25},
                "progressBps": 3000,
            },
            user=self.user,
        )
        self.assertIsNone(saved.errors, saved.errors)
        progress = saved.data["readingProgressSet"]["progress"]
        self.assertEqual(progress["page"], 4)
        self.assertEqual(progress["offsetRatio"], 0.25)
        self.assertEqual(progress["progressBps"], 3000)

        updated = run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 10},
                "progressBps": 9000,
            },
            user=self.user,
        )
        self.assertIsNone(updated.errors, updated.errors)
        self.assertEqual(ReadingProgress.objects.count(), 1)
        obj = ReadingProgress.objects.get()
        self.assertEqual(obj.locator, {"page": 10})
        self.assertEqual(obj.progress_bps, 9000)

        for bad_bps in (-1, 10001):
            bad = run_graphql(
                SET_PROGRESS,
                {
                    "assetId": str(self.asset.id),
                    "locator": {"page": 1},
                    "progressBps": bad_bps,
                },
                user=self.user,
            )
            self.assertIsNotNone(bad.errors)
        bad_ratio = run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 1, "offsetRatio": 1.5},
                "progressBps": 100,
            },
            user=self.user,
        )
        self.assertIsNotNone(bad_ratio.errors)

        foreign = run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 1},
                "progressBps": 100,
            },
            user=self.other,
        )
        self.assertIsNotNone(foreign.errors)
        self.assertEqual(
            foreign.errors[0].extensions["code"], "READER_ACCESS_DENIED"
        )

    def test_progress_returned_in_session_and_reader_access(self):
        run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 7},
                "progressBps": 6000,
            },
            user=self.user,
        )
        session = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertEqual(session.data["readerSession"]["progress"]["page"], 7)

        owner_view = run_graphql(
            "query ($id: UUID!) { book(id: $id) { %s } }" % READER_ACCESS_FIELDS,
            {"id": str(self.book.id)},
            user=self.user,
        )
        book_data = owner_view.data["book"]
        self.assertTrue(book_data["readerAccess"]["canRead"])
        self.assertTrue(book_data["readerAccess"]["hasPdf"])
        self.assertEqual(book_data["readerAccess"]["progressPage"], 7)
        self.assertEqual(book_data["readerAccess"]["progressBps"], 6000)

        guest_view = run_graphql(
            "query ($id: UUID!) { book(id: $id) { %s } }" % READER_ACCESS_FIELDS,
            {"id": str(self.book.id)},
        )
        guest_data = guest_view.data["book"]
        self.assertFalse(guest_data["readerAccess"]["canRead"])
        self.assertTrue(guest_data["readerAccess"]["hasPdf"])
        self.assertIsNone(guest_data["readerAccess"]["progressPage"])

    def test_public_metadata_does_not_expose_storage_fields(self):
        result = run_graphql(
            "query ($id: UUID!) { book(id: $id) { metaData } }",
            {"id": str(self.book.id)},
        )
        meta = json.loads(result.data["book"]["metaData"])
        self.assertEqual(meta, {"closer_look": "Public blurb"})

    def test_reader_disabled_setting(self):
        with override_settings(PDF_READER_ENABLED=False):
            result = run_graphql(
                READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
            )
        self.assertIsNotNone(result.errors)
        self.assertEqual(result.errors[0].extensions["code"], "READER_DISABLED")

    def test_continue_reading_lists_latest_read_permitted_books(self):
        run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 5},
                "progressBps": 4000,
            },
            user=self.user,
        )
        query = """
          query { continueReading(limit: 8) {
            assetId
            book { id title slug coverUrl author { id name } }
            progress { page progressBps lastReadAt }
          } }
        """
        result = run_graphql(query, user=self.user)
        self.assertIsNone(result.errors, result.errors)
        entries = result.data["continueReading"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["book"]["id"], str(self.book.id))
        self.assertEqual(entries[0]["progress"]["page"], 5)

        guest = run_graphql(query)
        self.assertEqual(guest.data["continueReading"], [])

        revoke_entitlement(self.entitlement, "Withdrawn")
        after_revoke = run_graphql(query, user=self.user)
        self.assertEqual(after_revoke.data["continueReading"], [])

    def test_my_library_includes_unread_owned_books_and_progress(self):
        query = """
          query ($limit: Int) {
            myLibrary(limit: $limit) {
              assetId
              book { id title slug coverUrl author { id name } }
              progress { page progressBps lastReadAt }
            }
          }
        """
        owner = run_graphql(query, {"limit": 20}, user=self.user)
        self.assertIsNone(owner.errors, owner.errors)
        entries = owner.data["myLibrary"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["book"]["id"], str(self.book.id))
        self.assertIsNone(entries[0]["progress"])

        run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 9},
                "progressBps": 5000,
            },
            user=self.user,
        )
        updated = run_graphql(query, {"limit": 20}, user=self.user)
        self.assertEqual(updated.data["myLibrary"][0]["progress"]["page"], 9)

        # An unpublished book with an existing purchase remains in the library.
        self.book.status = "unpublished"
        self.book.save(update_fields=["status"])
        still_there = run_graphql(query, {"limit": 20}, user=self.user)
        self.assertEqual(still_there.data["myLibrary"][0]["book"]["id"], str(self.book.id))

        guest = run_graphql(query, {"limit": 20})
        self.assertEqual(guest.data["myLibrary"], [])

        revoke_entitlement(self.entitlement, "Withdrawn")
        after_revoke = run_graphql(query, {"limit": 20}, user=self.user)
        self.assertEqual(after_revoke.data["myLibrary"], [])

    def test_my_library_deduplicates_books_and_respects_limit(self):
        second_book = make_book("Second Book")
        second_asset = make_asset(second_book)
        second_order = make_order(self.user)
        OrderItem.objects.create(
            order=second_order,
            book=second_book,
            quantity=1,
            unit_price=Decimal("20.00"),
        )
        grant_for_order(second_order)
        # A second purchase of the first book must not duplicate its library row.
        repeat_order = make_order(self.user)
        OrderItem.objects.create(
            order=repeat_order,
            book=self.book,
            quantity=1,
            unit_price=Decimal("20.00"),
        )
        grant_for_order(repeat_order)

        query = """
          query ($limit: Int) {
            myLibrary(limit: $limit) {
              book { id }
              progress { page }
            }
          }
        """
        all_entries = run_graphql(query, {"limit": 20}, user=self.user)
        ids = [entry["book"]["id"] for entry in all_entries.data["myLibrary"]]
        self.assertEqual(len(ids), 2)
        self.assertEqual(set(ids), {str(self.book.id), str(second_book.id)})

        limited = run_graphql(query, {"limit": 1}, user=self.user)
        self.assertEqual(len(limited.data["myLibrary"]), 1)

    def test_progress_persists_after_access_ends(self):
        run_graphql(
            SET_PROGRESS,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 2},
                "progressBps": 1000,
            },
            user=self.user,
        )
        revoke_entitlement(self.entitlement, "Withdrawn")
        self.assertEqual(ReadingProgress.objects.filter(user=self.user).count(), 1)
        denied = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertIsNotNone(denied.errors)


class ReaderBookmarkGraphQLTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.other = make_user("other")
        self.book = make_book()
        self.asset = make_asset(self.book)
        order = make_order(self.user)
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        self.entitlement = grant_for_order(order)[0]

    def test_create_list_session_and_delete_bookmark(self):
        created = run_graphql(
            """
            mutation ($assetId: UUID!, $locator: ReaderLocatorInput!, $label: String) {
              bookmarkCreate(assetId: $assetId, locator: $locator, label: $label) {
                bookmark { id assetId page offsetRatio label createdAt }
              }
            }
            """,
            {
                "assetId": str(self.asset.id),
                "locator": {"page": 12, "offsetRatio": 0.5},
                "label": "Chapter 2",
            },
            user=self.user,
        )
        self.assertIsNone(created.errors, created.errors)
        bookmark = created.data["bookmarkCreate"]["bookmark"]
        self.assertEqual(bookmark["page"], 12)
        self.assertEqual(bookmark["label"], "Chapter 2")

        session = run_graphql(
            READER_SESSION, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertEqual(len(session.data["readerSession"]["bookmarks"]), 1)

        listed = run_graphql(
            """
            query ($bookId: UUID!) {
              myBookmarks(bookId: $bookId) { id page label }
            }
            """,
            {"bookId": str(self.book.id)},
            user=self.user,
        )
        self.assertEqual(listed.data["myBookmarks"][0]["id"], bookmark["id"])

        foreign_delete = run_graphql(
            "mutation ($id: UUID!) { bookmarkDelete(id: $id) { ok } }",
            {"id": bookmark["id"]},
            user=self.other,
        )
        self.assertIsNotNone(foreign_delete.errors)
        self.assertEqual(Bookmark.objects.count(), 1)

        deleted = run_graphql(
            "mutation ($id: UUID!) { bookmarkDelete(id: $id) { ok } }",
            {"id": bookmark["id"]},
            user=self.user,
        )
        self.assertTrue(deleted.data["bookmarkDelete"]["ok"])
        self.assertEqual(Bookmark.objects.count(), 0)

    def test_bookmark_create_requires_access(self):
        result = run_graphql(
            """
            mutation ($assetId: UUID!, $locator: ReaderLocatorInput!) {
              bookmarkCreate(assetId: $assetId, locator: $locator) {
                bookmark { id }
              }
            }
            """,
            {"assetId": str(self.asset.id), "locator": {"page": 1}},
            user=self.other,
        )
        self.assertIsNotNone(result.errors)
        self.assertEqual(result.errors[0].extensions["code"], "READER_ACCESS_DENIED")


class FakeUpstream:
    def __init__(self, body, *, status=200, chunk_size=7):
        self._body = body
        self.status = status
        self._pos = 0
        self._chunk_size = chunk_size
        self.closed = False

    def read(self, size=-1):
        if self._pos >= len(self._body):
            return b""
        size = self._chunk_size if size < 0 else min(size, self._chunk_size)
        chunk = self._body[self._pos : self._pos + size]
        self._pos += len(chunk)
        return chunk

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


class AssetRegistrationTests(TestCase):
    def setUp(self):
        self.book = make_book()
        self.client_obj = SimpleNamespace(
            bucket_name="test-bucket",
            open_download=mock.Mock(),
        )
        self.pdf_bytes = b"%PDF-1.7\n" + b"x" * 200

    def _client_for(self, data):
        self.client_obj.open_download.side_effect = lambda *a, **k: FakeUpstream(data)
        return self.client_obj

    def test_register_creates_hashed_asset_and_is_idempotent(self):
        from apps.catalog.services.assets import register_pdf_asset

        asset, created = register_pdf_asset(
            self.book, "folder/book.pdf", self._client_for(self.pdf_bytes)
        )
        self.assertTrue(created)
        self.assertEqual(asset.size_bytes, len(self.pdf_bytes))
        self.assertEqual(asset.sha256, hashlib.sha256(self.pdf_bytes).hexdigest())
        self.assertEqual(asset.file_name, "book.pdf")
        self.assertEqual(asset.storage_key, "folder/book.pdf")
        self.assertTrue(asset.is_active)
        self.assertTrue(asset.version_label.startswith("pdf-"))

        self.client_obj.open_download.side_effect = AssertionError("should not re-download")
        again, created_again = register_pdf_asset(
            self.book, "folder/book.pdf", self.client_obj
        )
        self.assertFalse(created_again)
        self.assertEqual(again.pk, asset.pk)

    def test_replacement_retires_previous_asset_and_keeps_old_row(self):
        from apps.catalog.services.assets import register_pdf_asset

        old, _ = register_pdf_asset(
            self.book, "folder/old.pdf", self._client_for(self.pdf_bytes)
        )
        new_bytes = b"%PDF-1.7\n" + b"y" * 300
        new, created = register_pdf_asset(
            self.book, "folder/new.pdf", self._client_for(new_bytes)
        )
        self.assertTrue(created)
        old.refresh_from_db()
        self.assertFalse(old.is_active)
        self.assertTrue(new.is_active)
        self.assertGreater(new.position, old.position)
        self.assertEqual(DigitalAsset.objects.filter(book=self.book).count(), 2)

    def test_metadata_size_mismatch_fails_loudly(self):
        from apps.catalog.services.assets import (
            AssetRegistrationError,
            register_pdf_asset,
        )

        with self.assertRaises(AssetRegistrationError):
            register_pdf_asset(
                self.book,
                "folder/book.pdf",
                self._client_for(self.pdf_bytes),
                metadata={"pdf_size_bytes": len(self.pdf_bytes) + 1},
            )


class EntitlementAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        self.user = make_user()
        self.book = make_book()
        self.asset = make_asset(self.book)
        self.entitlement = Entitlement.objects.create(
            user=self.user,
            book=self.book,
            status=Entitlement.Status.ACTIVE,
            granted_at=timezone.now(),
        )
        self.client.force_login(self.admin)
        self.url = reverse("admin:library_entitlement_changelist")

    def test_superuser_can_revoke_from_admin_action(self):
        response = self.client.post(
            self.url,
            {
                "action": "revoke_access",
                "_selected_action": [str(self.entitlement.pk)],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.entitlement.refresh_from_db()
        self.assertEqual(self.entitlement.status, Entitlement.Status.REVOKED)
        self.assertEqual(self.entitlement.revocation_reason, "Revoked by staff")

    def test_non_superuser_cannot_revoke(self):
        staff = make_user("staff", is_staff=True)
        self.client.force_login(staff)
        response = self.client.post(
            self.url,
            {
                "action": "revoke_access",
                "_selected_action": [str(self.entitlement.pk)],
                "select_across": "0",
                "index": "0",
            },
        )
        self.entitlement.refresh_from_db()
        self.assertEqual(self.entitlement.status, Entitlement.Status.ACTIVE)
        self.assertIn(response.status_code, (302, 403))

    def test_digital_asset_admin_hides_storage_keys_from_non_superuser(self):
        staff = make_user("viewer", is_staff=True)
        from django.contrib.auth.models import Permission

        permission = Permission.objects.get(codename="view_digitalasset")
        staff.user_permissions.add(permission)
        self.asset.storage_key = "private/keys/test-book.pdf"
        self.asset.save(update_fields=["storage_key"])
        self.client.force_login(staff)
        response = self.client.get(
            reverse("admin:catalog_digitalasset_change", args=[self.asset.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "test-bucket")
        self.assertNotContains(response, self.asset.storage_key)


class ReaderTicketTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.book = make_book()
        self.asset = make_asset(self.book)
        self.entitlement = Entitlement.objects.create(
            user=self.user,
            book=self.book,
            status=Entitlement.Status.ACTIVE,
            granted_at=timezone.now(),
        )

    def test_ticket_is_capped_at_entitlement_expiry(self):
        self.entitlement.expires_at = timezone.now() + timedelta(minutes=5)
        self.entitlement.save(update_fields=["expires_at"])
        ticket, expires_at = issue_reader_ticket(
            self.user, self.entitlement, self.asset
        )
        self.assertLessEqual(expires_at, self.entitlement.expires_at)
        self.assertAlmostEqual(expires_at, self.entitlement.expires_at, delta=1)

    def test_expired_entitlement_cannot_issue_or_verify_ticket(self):
        now = timezone.now()
        self.entitlement.granted_at = now - timedelta(hours=2)
        self.entitlement.expires_at = now - timedelta(hours=1)
        self.entitlement.save(update_fields=["granted_at", "expires_at"])
        with self.assertRaises(ReaderAccessDenied):
            issue_reader_ticket(self.user, self.entitlement, self.asset)

    def test_expired_or_tampered_ticket_rejected(self):
        past = timezone.now() - timedelta(hours=1)
        ticket, _ = issue_reader_ticket(
            self.user, self.entitlement, self.asset, now=past
        )
        with self.assertRaises(Exception):
            verify_reader_ticket(ticket)
        with self.assertRaises(Exception):
            verify_reader_ticket("not-a-ticket")
        with self.assertRaises(Exception):
            verify_reader_ticket("")

    def test_parse_range_header(self):
        self.assertIsNone(parse_range_header(None, 100))
        self.assertEqual(parse_range_header("bytes=0-9", 100), (0, 9))
        self.assertEqual(parse_range_header("bytes=90-", 100), (90, 99))
        self.assertEqual(parse_range_header("bytes=-10", 100), (90, 99))
        self.assertEqual(parse_range_header("bytes=50-500", 100), (50, 99))
        for bad in (
            "items=0-1",
            "bytes=0-1,3-4",
            "bytes=-",
            "bytes=-0",
            "bytes=100-",
            "bytes=50-10",
            "bytes=abc-def",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(RangeNotSatisfiable):
                    parse_range_header(bad, 100)


@mock.patch("apps.library.views.B2Client")
class ReaderDeliveryViewTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.other = make_user("other")
        self.book = make_book()
        self.asset = make_asset(self.book)
        self.asset.size_bytes = 100
        self.asset.storage_key = "private/secret/key.pdf"
        self.asset.save(update_fields=["size_bytes", "storage_key"])
        order = make_order(self.user)
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("20.00")
        )
        self.entitlement = grant_for_order(order)[0]
        self.body = bytes(range(100))
        self.client.force_login(self.user)
        self.url = reverse("reader-asset-content", args=[self.asset.id])
        self.ticket, _ = issue_reader_ticket(self.user, self.entitlement, self.asset)

    def _headers(self, ticket=None, range_header=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {ticket or self.ticket}"}
        if range_header is not None:
            headers["HTTP_RANGE"] = range_header
        return headers

    def test_anonymous_and_bad_tickets_are_rejected(self, b2_cls):
        self.client.logout()
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "authentication_required")

        self.client.force_login(self.user)
        missing = self.client.get(self.url)
        self.assertEqual(missing.status_code, 401)
        bad = self.client.get(self.url, **self._headers("bogus"))
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.json()["error"], "invalid_ticket")

    def test_foreign_session_and_asset_mismatch_rejected(self, b2_cls):
        self.client.force_login(self.other)
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 401)

        other_asset = make_asset(self.book, key="different.pdf", position=1)
        self.client.force_login(self.user)
        mismatch = self.client.get(
            reverse("reader-asset-content", args=[other_asset.id]), **self._headers()
        )
        self.assertEqual(mismatch.status_code, 401)
        b2_cls.return_value.open_download.assert_not_called()

    def test_revoked_access_blocks_even_valid_ticket(self, b2_cls):
        revoke_entitlement(self.entitlement, "Refunded")
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"], "access_revoked")
        b2_cls.return_value.open_download.assert_not_called()

    def test_expired_access_returns_access_expired(self, b2_cls):
        now = timezone.now()
        self.entitlement.granted_at = now - timedelta(hours=2)
        self.entitlement.expires_at = now - timedelta(hours=1)
        self.entitlement.save(update_fields=["granted_at", "expires_at"])
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"], "access_expired")

    def test_expired_ticket_rejected(self, b2_cls):
        expired_ticket, _ = issue_reader_ticket(
            self.user,
            self.entitlement,
            self.asset,
            now=timezone.now() - timedelta(hours=1),
        )
        response = self.client.get(self.url, **self._headers(expired_ticket))
        self.assertEqual(response.status_code, 401)

    def test_full_request_streams_from_b2_without_storage_leaks(self, b2_cls):
        upstream = FakeUpstream(self.body)
        b2_cls.return_value.open_download.return_value = upstream
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), self.body)
        self.assertTrue(upstream.closed)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(response["Accept-Ranges"], "bytes")
        self.assertEqual(response["Content-Length"], "100")
        self.assertIn("inline", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        b2_cls.return_value.open_download.assert_called_once_with(
            self.asset.storage_key, headers={}
        )
        for key, value in response.headers.items():
            self.assertNotIn("test-bucket", value)
            self.assertNotIn(self.asset.storage_key, value)

    def test_range_request_forwards_range_and_returns_partial(self, b2_cls):
        requested = self.body[10:20]
        upstream = FakeUpstream(requested, status=206)
        b2_cls.return_value.open_download.return_value = upstream
        response = self.client.get(self.url, **self._headers(range_header="bytes=10-19"))
        self.assertEqual(response.status_code, 206)
        self.assertEqual(b"".join(response.streaming_content), requested)
        self.assertEqual(response["Content-Range"], "bytes 10-19/100")
        self.assertEqual(response["Content-Length"], "10")
        self.assertEqual(response["Accept-Ranges"], "bytes")
        b2_cls.return_value.open_download.assert_called_once_with(
            self.asset.storage_key, headers={"Range": "bytes=10-19"}
        )

    def test_suffix_range_and_head(self, b2_cls):
        upstream = FakeUpstream(self.body[90:], status=206)
        b2_cls.return_value.open_download.return_value = upstream
        response = self.client.get(self.url, **self._headers(range_header="bytes=-10"))
        self.assertEqual(response.status_code, 206)
        self.assertEqual(b"".join(response.streaming_content), self.body[90:])
        self.assertEqual(response["Content-Range"], "bytes 90-99/100")

        b2_cls.return_value.open_download.reset_mock()
        head = self.client.head(self.url, **self._headers(range_header="bytes=0-9"))
        self.assertEqual(head.status_code, 206)
        self.assertEqual(head["Content-Range"], "bytes 0-9/100")
        self.assertEqual(head["Content-Length"], "10")
        b2_cls.return_value.open_download.assert_not_called()

    def test_unsatisfiable_and_malformed_ranges_return_416(self, b2_cls):
        for header in ("bytes=100-200", "bytes=5-2", "bytes=0-1,3-4", "bytes=-0"):
            with self.subTest(header=header):
                response = self.client.get(self.url, **self._headers(range_header=header))
                self.assertEqual(response.status_code, 416)
                self.assertEqual(response["Content-Range"], "bytes */100")
                self.assertEqual(response.json()["error"], "range_not_satisfiable")
        b2_cls.return_value.open_download.assert_not_called()

    def test_upstream_ignoring_range_is_trimmed_locally(self, b2_cls):
        upstream = FakeUpstream(self.body, status=200)
        b2_cls.return_value.open_download.return_value = upstream
        response = self.client.get(self.url, **self._headers(range_header="bytes=20-29"))
        self.assertEqual(response.status_code, 206)
        self.assertEqual(b"".join(response.streaming_content), self.body[20:30])
        self.assertEqual(response["Content-Range"], "bytes 20-29/100")
        self.assertTrue(upstream.closed)

    def test_upstream_errors_are_generic(self, b2_cls):
        from apps.catalog.backblaze import B2Error, B2HTTPError

        b2_cls.return_value.open_download.side_effect = B2HTTPError(500, "secret-key")
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("secret-key", response.content.decode())

        b2_cls.return_value.open_download.side_effect = B2Error("secret-key")
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 502)

        b2_cls.return_value.open_download.side_effect = B2HTTPError(404, "missing")
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 404)

    def test_retired_asset_remains_deliverable(self, b2_cls):
        self.asset.is_active = False
        self.asset.save(update_fields=["is_active"])
        upstream = FakeUpstream(self.body)
        b2_cls.return_value.open_download.return_value = upstream
        response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), self.body)

    def test_disabled_reader_returns_404(self, b2_cls):
        with override_settings(PDF_READER_ENABLED=False):
            response = self.client.get(self.url, **self._headers())
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "reader_disabled")

    def test_post_not_allowed(self, b2_cls):
        response = self.client.post(self.url, **self._headers())
        self.assertEqual(response.status_code, 405)

    def test_legacy_anonymous_download_route_is_gone(self, b2_cls):
        response = self.client.get(f"/api/b2/{self.book.slug}/download/")
        self.assertEqual(response.status_code, 404)
