"""Tests for the admin operations dashboard and KetabyAdminSite."""

from datetime import timedelta
from decimal import Decimal

from django.contrib import admin
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.core.admin_dashboard import get_dashboard_context
from apps.core.models import NewsletterSubscriber
from apps.orders.models import Order
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review


def make_book(title, *, stock=10, status=BookStatus.PUBLISHED):
    return Book.objects.create(
        title=title, stock=stock, price=Decimal("20.00"), status=status
    )


def make_order(status=Order.Status.PLACED, total="100.00", created_at=None):
    order = Order.objects.create(
        email="reader@example.com",
        first_name="Ada",
        last_name="Lovelace",
        street="1 Book St",
        city="Cairo",
        postal_code="12345",
        status=status,
        total_price=Decimal(total),
    )
    if created_at is not None:
        Order.objects.filter(pk=order.pk).update(created_at=created_at)
    return order


class DashboardContextTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        self.staff = User.objects.create_user(
            username="staff", email="staff@example.com", password="secret12345",
            is_staff=True,
        )
        self.published = make_book("Published", stock=10)
        make_book("Draft", stock=0, status=BookStatus.DRAFT)
        make_book("Low", stock=3)
        make_book("Out", stock=0)

        now = timezone.now()
        self.today_order = make_order(total="100.00", created_at=now)
        make_order(total="50.00", created_at=now - timedelta(days=3))
        make_order(
            status=Order.Status.CANCELLED,
            total="999.00",
            created_at=now - timedelta(days=10),
        )
        make_order(total="80.00", created_at=now - timedelta(days=10))

        Review.objects.create(
            book=self.published,
            user=self.staff,
            rating=5,
            body="A reader review with enough characters.",
            status=ReviewStatus.PENDING,
        )
        Review.objects.create(
            book=self.published,
            user=self.superuser,
            rating=4,
            body="Another reader review with enough characters.",
            status=ReviewStatus.PUBLISHED,
        )
        NewsletterSubscriber.objects.create(email="reader@example.com")

    def test_superuser_sees_all_kpis_and_excludes_cancelled_revenue(self):
        ctx = get_dashboard_context(self.superuser)
        kpis = ctx["kpis"]
        self.assertEqual(kpis["published_books"], 3)
        self.assertEqual(kpis["low_stock_books"], 3)
        self.assertEqual(kpis["out_of_stock_books"], 2)
        self.assertEqual(kpis["orders_today"], 1)
        self.assertEqual(kpis["orders_7d"], 2)
        self.assertEqual(kpis["pending_reviews"], 1)
        self.assertEqual(kpis["newsletter_subscribers"], 1)
        self.assertEqual(kpis["user_count"], 2)
        # 100 + 50 + 80 (ignores the 999 cancelled order and the >7d bucket)
        self.assertEqual(kpis["gross_revenue"], Decimal("230.00"))
        self.assertTrue(ctx["show_revenue"])
        self.assertEqual(len(ctx["trend"]), 7)
        self.assertEqual(sum(bucket["orders"] for bucket in ctx["trend"]), 2)
        self.assertEqual(len(ctx["latest_orders"]), 4)
        self.assertEqual(len(ctx["pending_review_list"]), 1)
        self.assertEqual(len(ctx["low_stock_list"]), 3)

    def test_staff_does_not_see_revenue_or_user_count(self):
        ctx = get_dashboard_context(self.staff)
        self.assertFalse(ctx["show_revenue"])
        self.assertIsNone(ctx["kpis"]["gross_revenue"])
        self.assertIsNone(ctx["kpis"]["user_count"])


class KetabyAdminSiteTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        self.staff = User.objects.create_user(
            username="staff", email="staff@example.com", password="secret12345",
            is_staff=True,
        )
        self.index_url = reverse("admin:index")

    def test_custom_site_installed(self):
        from apps.core.admin_site import KetabyAdminSite

        self.assertIsInstance(admin.site, KetabyAdminSite)
        self.assertEqual(admin.site.site_header, "Ketaby Administration")

    def test_index_denies_anonymous_users(self):
        response = self.client.get(self.index_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response["Location"])

    def test_index_renders_dashboard_and_branding_for_staff(self):
        from django.contrib.auth.models import Permission

        self.staff.user_permissions.add(
            Permission.objects.get(codename="view_book"),
            Permission.objects.get(codename="view_order"),
            Permission.objects.get(codename="view_review"),
        )
        self.client.force_login(self.staff)
        response = self.client.get(self.index_url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Ketaby Administration", html)
        self.assertIn("Operations", html)
        self.assertIn("Published books", html)
        self.assertIn("ketaby_admin.css", html)
        self.assertNotIn("Gross revenue", html)
        apps = [app["app_label"] for app in response.context["app_list"]]
        self.assertEqual(apps[:3], ["catalog", "orders", "reviews"])
        self.assertNotIn("auth", apps)
        self.assertNotIn("admin", apps)

    def test_superuser_index_shows_revenue_and_user_count(self):
        self.client.force_login(self.superuser)
        response = self.client.get(self.index_url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Gross revenue", html)
        self.assertIn("Users", html)


class BootstrapAdminGroupsTests(TestCase):
    def test_command_is_idempotent_and_withholds_delete_and_accounts(self):
        from django.contrib.auth.models import Group
        from django.core.management import call_command

        from io import StringIO

        call_command("bootstrap_admin_groups", stdout=StringIO())
        call_command("bootstrap_admin_groups", stdout=StringIO())
        self.assertEqual(Group.objects.filter(name="Catalog & Orders Staff").count(), 1)
        staff = Group.objects.get(name="Catalog & Orders Staff")
        codes = set(staff.permissions.values_list("content_type__app_label", "codename"))
        self.assertIn(("catalog", "change_book"), codes)
        self.assertIn(("orders", "change_order"), codes)
        self.assertIn(("reviews", "change_review"), codes)
        self.assertFalse(any(label == "accounts" for label, _ in codes))
        self.assertFalse(any(code.startswith("delete_") for _, code in codes))
        self.assertFalse(any(code.startswith("add_") for _, code in codes))

        moderators = Group.objects.get(name="Moderators")
        mod_codes = set(
            moderators.permissions.values_list("content_type__app_label", "codename")
        )
        self.assertEqual(
            mod_codes, {("reviews", "view_review"), ("reviews", "change_review")}
        )
