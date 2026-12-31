"""Admin API auth, CSRF, shell, and dashboard tests."""

from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User

from .helpers import (
    add_group,
    grant_perms,
    make_book,
    make_customer,
    make_order,
    make_review,
    make_staff,
    make_superuser,
    post_json,
)


class AdminAuthTests(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.staff = add_group(make_staff("staff"), "Catalog & Orders Staff")
        self.customer = make_customer()

    def test_me_anonymous_401_and_non_staff_403(self):
        response = self.client.get(reverse("admin-api-me"))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "unauthenticated")

        self.client.force_login(self.customer)
        response = self.client.get(reverse("admin-api-me"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_staff")

    def test_me_returns_capabilities_and_nav_counts(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin-api-me"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["user"]["username"], "staff")
        self.assertFalse(data["user"]["isSuperuser"])
        caps = data["capabilities"]
        self.assertTrue(caps["books"]["view"])
        self.assertTrue(caps["books"]["change"])
        self.assertFalse(caps["books"]["add"])
        self.assertFalse(caps["books"]["delete"])
        self.assertTrue(caps["orders"]["change"])
        self.assertFalse(caps["orders"]["delete"])
        self.assertTrue(caps["reviews"]["change"])
        self.assertFalse(caps["reviews"]["delete"])
        self.assertFalse(caps["accounts"])
        self.assertFalse(caps["dashboardRevenue"])
        self.assertEqual(
            set(data["navCounts"].keys()), {"pendingReviews", "lowStock"}
        )

    def test_login_staff_by_username_and_email(self):
        for identifier in ("admin", "admin@example.com"):
            response = post_json(
                self.client,
                reverse("admin-api-login"),
                {"identifier": identifier, "password": "secret12345"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["user"]["username"], "admin")
            self.assertTrue(response.json()["capabilities"]["accounts"])
            self.client.post(reverse("admin-api-logout"))

    def test_login_rejects_non_staff_without_creating_session(self):
        response = post_json(
            self.client,
            reverse("admin-api-login"),
            {"identifier": "reader", "password": "secret12345"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_staff")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_rejects_bad_password(self):
        response = post_json(
            self.client,
            reverse("admin-api-login"),
            {"identifier": "admin", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "invalid_credentials")

    def test_logout(self):
        self.client.force_login(self.staff)
        response = post_json(self.client, reverse("admin-api-logout"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.client.get(reverse("admin-api-me")).status_code, 401
        )

    def test_csrf_enforced_on_admin_mutations_and_login(self):
        book = make_book()
        client = Client(enforce_csrf_checks=True)

        response = post_json(
            client,
            reverse("admin-api-login"),
            {"identifier": "admin", "password": "secret12345"},
        )
        self.assertEqual(response.status_code, 403)

        csrf_response = client.get(reverse("csrf-cookie"))
        token = csrf_response.json()["csrfToken"]
        response = client.post(
            reverse("admin-api-login"),
            data='{"identifier": "admin", "password": "secret12345"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        # login() rotates the CSRF token; fetch the fresh one.
        token = client.get(reverse("csrf-cookie")).json()["csrfToken"]

        url = reverse("admin-api-books-bulk")
        payload = {"action": "draft", "ids": [str(book.pk)]}
        response = post_json(client, url, payload)
        self.assertEqual(response.status_code, 403)
        response = client.post(
            url,
            data=__import__("json").dumps(payload),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        book.refresh_from_db()
        self.assertEqual(book.status, "draft")

    def test_admin_spa_shell_served_without_auth(self):
        for path in ("/admin/", "/admin/books/some-id", "/admin/orders?status=placed"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Ketaby Admin")
        # Direct API calls still require auth.
        self.assertEqual(
            self.client.get(reverse("admin-api-dashboard")).status_code, 401
        )


class AdminDashboardApiTests(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.staff = make_staff("plainstaff")
        self.book = make_book("Published", stock=10)
        make_book("Low", stock=3)
        make_book("Out", stock=0)
        make_order(total="100.00", book=self.book)
        make_order(
            status="cancelled", total="999.00", book=self.book, email="c@example.com"
        )
        reader = make_customer("dashreader")
        make_review(self.book, reader, status="pending")

    def test_superuser_sees_revenue_and_user_count(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("admin-api-dashboard"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["showRevenue"])
        self.assertEqual(data["kpis"]["publishedBooks"], 3)
        self.assertEqual(data["kpis"]["lowStockBooks"], 2)
        self.assertEqual(data["kpis"]["outOfStockBooks"], 1)
        self.assertEqual(data["kpis"]["pendingReviews"], 1)
        self.assertEqual(data["kpis"]["grossRevenue"], "100.00")
        self.assertEqual(data["kpis"]["userCount"], 3)
        self.assertEqual(len(data["trend"]), 7)
        self.assertEqual(data["trend"][-1]["revenue"], "100.00")
        self.assertEqual(len(data["latestOrders"]), 2)
        self.assertEqual(data["navCounts"]["pendingReviews"], 1)
        self.assertEqual(data["navCounts"]["lowStock"], 2)

    def test_staff_does_not_see_revenue_or_user_count(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin-api-dashboard"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["showRevenue"])
        self.assertIsNone(data["kpis"]["grossRevenue"])
        self.assertIsNone(data["kpis"]["userCount"])
        self.assertTrue(all(bucket["revenue"] is None for bucket in data["trend"]))
        self.assertEqual(data["pendingReviews"][0]["bookTitle"], "Published")
