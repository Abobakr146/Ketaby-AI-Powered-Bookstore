"""Tests for catalog admin inventory controls and bulk operations."""

from decimal import Decimal

from django.contrib import admin
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth.models import Permission
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Publisher
from apps.catalog.services import restock, set_price, set_stock


def make_book(title, *, stock=5, price="19.99", status=BookStatus.PUBLISHED, **kwargs):
    return Book.objects.create(
        title=title,
        stock=stock,
        price=Decimal(price) if price is not None else None,
        status=status,
        **kwargs,
    )


class InventoryFilterTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        self.client.force_login(self.admin_user)
        self.out = make_book("Out", stock=0)
        self.low = make_book("Low", stock=5)
        self.in_stock = make_book("Ok", stock=6)
        self.no_price = make_book("Unpriced", stock=3, price=None)
        self.url = reverse("admin:catalog_book_changelist")

    def _ids(self, query=""):
        response = self.client.get(self.url + query)
        self.assertEqual(response.status_code, 200)
        return set(response.context["cl"].result_list._result_cache)

    def test_low_stock_filter_boundaries(self):
        self.assertEqual(self._ids("?stock_level=out"), {self.out})
        self.assertEqual(self._ids("?stock_level=low"), {self.low, self.no_price})
        self.assertEqual(self._ids("?stock_level=in"), {self.in_stock})

    def test_missing_price_filter(self):
        self.assertEqual(self._ids("?price_state=missing"), {self.no_price})
        self.assertEqual(
            self._ids("?price_state=priced"), {self.out, self.low, self.in_stock}
        )

    def test_search_by_author_and_publisher_deduplicates(self):
        author = Author.objects.create(name="Ada Byron")
        publisher = Publisher.objects.create(name="Analytical Press")
        self.low.author.add(author)
        self.low.publisher = publisher
        self.low.save()
        self.assertEqual(self._ids("?q=Ada+Byron"), {self.low})
        self.assertEqual(self._ids("?q=Analytical+Press"), {self.low})

    def test_book_add_and_change_forms_load(self):
        # The slug is prepopulated on add but read-only on change; both views
        # must render without a KeyError from prepopulated_fields.
        add_response = self.client.get(reverse("admin:catalog_book_add"))
        self.assertEqual(add_response.status_code, 200)
        change_response = self.client.get(
            reverse("admin:catalog_book_change", args=[self.low.pk])
        )
        self.assertEqual(change_response.status_code, 200)
        self.assertContains(change_response, self.low.slug)


class InventoryServiceTests(TestCase):
    def setUp(self):
        self.a = make_book("A", stock=10, price="10.00")
        self.b = make_book("B", stock=4, price="20.00")

    def test_set_stock_and_restock(self):
        ids = [self.a.pk, self.b.pk]
        self.assertEqual(set_stock(ids, 3), 2)
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual((self.a.stock, self.b.stock), (3, 3))
        self.assertEqual(restock(ids, 5), 2)
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual((self.a.stock, self.b.stock), (8, 8))

    def test_negative_values_rejected(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            set_stock([self.a.pk], -1)
        with self.assertRaises(ValidationError):
            restock([self.a.pk], -2)
        with self.assertRaises(ValidationError):
            set_price([self.a.pk], "-5.00")
        self.a.refresh_from_db()
        self.assertEqual(self.a.stock, 10)
        self.assertEqual(self.a.price, Decimal("10.00"))


class BookAdminActionTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        self.client.force_login(self.admin_user)
        self.book = make_book("Normal", stock=10, price="25.00")
        self.changelist_url = reverse("admin:catalog_book_changelist")
        self.bulk_url = reverse("admin:catalog_book_bulk_value")

    def _post_action(self, action, books):
        return self.client.post(
            self.changelist_url,
            {"action": action, "_selected_action": [str(b.pk) for b in books]},
            follow=True,
        )

    def test_status_actions_update_books_and_log(self):
        response = self._post_action("unpublish_books", [self.book])
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, BookStatus.UNPUBLISHED)
        self.assertTrue(LogEntry.objects.filter(action_flag=CHANGE).exists())
        self._post_action("block_books", [self.book])
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, BookStatus.BLOCKED)
        self._post_action("mark_draft_books", [self.book])
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, BookStatus.DRAFT)
        self._post_action("publish_books", [self.book])
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, BookStatus.PUBLISHED)

    def test_publish_warns_on_missing_price_or_zero_stock(self):
        broken = make_book("Broken", stock=0, price=None, status=BookStatus.DRAFT)
        response = self._post_action("publish_books", [broken])
        broken.refresh_from_db()
        self.assertEqual(broken.status, BookStatus.PUBLISHED)
        messages = [str(m) for m in response.context["messages"]]
        self.assertTrue(any("no price or no stock" in m for m in messages))

    def test_set_stock_confirmation_then_apply(self):
        response = self._post_action("set_stock_action", [self.book])
        self.assertContains(response, "Set stock to")
        self.assertContains(response, "Normal")
        response = self.client.post(
            self.bulk_url,
            {
                "operation": "set_stock",
                "value": "12",
                "_selected_action": [str(self.book.pk)],
                "next": self.changelist_url,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 12)

    def test_restock_uses_atomic_addition(self):
        self.client.post(
            self.bulk_url,
            {
                "operation": "restock",
                "value": "7",
                "_selected_action": [str(self.book.pk)],
                "next": self.changelist_url,
            },
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 17)

    def test_set_price_and_reject_negative_value(self):
        response = self.client.post(
            self.bulk_url,
            {
                "operation": "set_price",
                "value": "-3",
                "_selected_action": [str(self.book.pk)],
                "next": self.changelist_url,
            },
            follow=True,
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.price, Decimal("25.00"))
        self.assertTrue(
            any("negative" in str(m).lower() for m in response.context["messages"])
        )
        self.client.post(
            self.bulk_url,
            {
                "operation": "set_price",
                "value": "39.50",
                "_selected_action": [str(self.book.pk)],
                "next": self.changelist_url,
            },
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.price, Decimal("39.50"))

    def test_non_superuser_cannot_edit_import_fields_or_slug(self):
        staff = User.objects.create_user(
            username="staff", email="staff@example.com", password="secret12345",
            is_staff=True,
        )
        staff.user_permissions.add(
            Permission.objects.get(codename="view_book"),
            Permission.objects.get(codename="change_book"),
        )
        self.client.force_login(staff)
        request = RequestFactory().get(self.changelist_url)
        request.user = staff
        model_admin = admin.site._registry[Book]
        readonly = model_admin.get_readonly_fields(request, self.book)
        for field in ("meta_data", "drm_protected", "subscription_eligible", "slug"):
            self.assertIn(field, readonly)
        superuser_request = RequestFactory().get(self.changelist_url)
        superuser_request.user = self.admin_user
        self.assertNotIn("meta_data", model_admin.get_readonly_fields(superuser_request, self.book))
