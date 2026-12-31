"""Admin API order fulfillment and review moderation tests."""

from datetime import timedelta
from types import SimpleNamespace

from django.contrib.admin.models import CHANGE, LogEntry
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.graphql.api import schema
from apps.orders.models import Order
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote

from .helpers import (
    add_group,
    grant_perms,
    make_book,
    make_customer,
    make_order,
    make_review,
    make_staff,
    make_superuser,
    patch_json,
    post_json,
)

BOOK_RATINGS = """
query($id: UUID!) {
  book(id: $id) { averageRating totalReviews }
}
"""


def book_rating(book):
    result = schema.execute(
        BOOK_RATINGS,
        variables={"id": str(book.pk)},
        context=SimpleNamespace(user=None),
    )
    assert result.errors is None, result.errors
    return result.data["book"]


class OrderApiTests(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.staff = add_group(make_staff("staff"), "Catalog & Orders Staff")
        self.viewer = grant_perms(make_staff("viewer"), "orders.view_order")
        self.reader = make_customer("buyer")
        self.book = make_book("Ordered Book", stock=10, price="20.00")
        self.order = make_order(
            book=self.book,
            quantity=3,
            status=Order.Status.PLACED,
            user=self.reader,
            total="60.00",
            decrement_stock=True,
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 7)
        self.list_url = reverse("admin-api-orders")
        self.detail_url = reverse("admin-api-order-detail", args=[self.order.pk])
        self.transition_url = reverse(
            "admin-api-order-transition", args=[self.order.pk]
        )
        self.bulk_url = reverse("admin-api-orders-bulk-transition")

    def test_list_filters_search_and_item_count(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], 1)
        row = data["results"][0]
        self.assertEqual(row["id"], self.order.pk)
        self.assertEqual(row["itemCount"], 1)
        self.assertEqual(row["totalPrice"], "60.00")
        self.assertEqual(row["status"], "placed")

        for search in ("reader@example.com", f"#{self.order.pk}", str(self.order.pk)):
            response = self.client.get(self.list_url, {"search": search})
            self.assertEqual(response.json()["count"], 1, search)
        self.assertEqual(
            self.client.get(self.list_url, {"search": "nobody"}).json()["count"], 0
        )

        other = make_order(
            status=Order.Status.CANCELLED,
            email="other@example.com",
            total="10.00",
        )
        self.assertEqual(
            self.client.get(self.list_url, {"status": "placed"}).json()["count"], 1
        )
        self.assertEqual(
            self.client.get(self.list_url, {"status": "cancelled"}).json()["count"], 1
        )
        self.assertEqual(
            self.client.get(self.list_url, {"payment_method": "paypal"}).json()["count"],
            0,
        )
        self.assertEqual(
            self.client.get(self.list_url, {"created_after": "2099-01-01"}).json()["count"],
            0,
        )
        for params in (
            {"status": "bogus"},
            {"created_after": "not-a-date"},
            {"sort": "bogus"},
        ):
            self.assertEqual(self.client.get(self.list_url, params).status_code, 400)
        self.assertTrue(other.pk)

    def test_detail_allowed_transitions_and_readonly_shape(self):
        self.client.force_login(self.viewer)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        order = response.json()["order"]
        self.assertEqual(order["allowedTransitions"], ["fulfilled", "cancelled"])
        self.assertEqual(order["email"], "reader@example.com")
        self.assertEqual(order["user"]["username"], "buyer")
        self.assertEqual(order["totalPrice"], "60.00")
        self.assertEqual(order["items"][0]["quantity"], 3)
        self.assertEqual(order["items"][0]["unitPrice"], "20.00")
        self.assertEqual(order["items"][0]["book"]["title"], "Ordered Book")

        pending = make_order(
            status=Order.Status.PENDING,
            book=self.book,
            email="pending@example.com",
        )
        pending_url = reverse("admin-api-order-detail", args=[pending.pk])
        self.assertEqual(
            self.client.get(pending_url).json()["order"]["allowedTransitions"],
            ["placed", "cancelled"],
        )
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.detail_url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.detail_url).status_code, 401)

    def test_cancel_restores_stock_once_and_logs(self):
        self.client.force_login(self.staff)
        response = post_json(self.client, self.transition_url, {"status": "cancelled"})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["order"]["status"], "cancelled")
        self.assertEqual(data["order"]["allowedTransitions"], [])
        self.assertEqual(data["warnings"], [])
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 10)

        entry = LogEntry.objects.filter(
            content_type__app_label="orders", object_id=str(self.order.pk)
        ).first()
        self.assertIsNotNone(entry)
        self.assertEqual(entry.user, self.staff)
        self.assertEqual(entry.action_flag, CHANGE)
        self.assertIn("placed to cancelled", entry.change_message)
        self.assertIn("Cancelled from admin; stock restored.", entry.change_message)

        response = post_json(self.client, self.transition_url, {"status": "cancelled"})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "invalid_transition")
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 10)

    def test_transition_rules_and_reason(self):
        book = make_book("Rules Book", stock=5)
        order = make_order(
            status=Order.Status.PENDING,
            book=book,
            quantity=1,
            total="20.00",
            decrement_stock=True,
        )
        url = reverse("admin-api-order-transition", args=[order.pk])
        self.client.force_login(self.staff)

        response = post_json(
            self.client, url, {"status": "fulfilled", "reason": "jump"}
        )
        self.assertEqual(response.status_code, 409)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

        response = post_json(
            self.client, url, {"status": "placed", "reason": "Payment cleared"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            LogEntry.objects.filter(
                content_type__app_label="orders",
                object_id=str(order.pk),
                change_message__contains="Reason: Payment cleared",
            ).exists()
        )
        response = post_json(self.client, url, {"status": "fulfilled"})
        self.assertEqual(response.status_code, 200)
        response = post_json(self.client, url, {"status": "cancelled"})
        self.assertEqual(response.status_code, 409)
        book.refresh_from_db()
        self.assertEqual(book.stock, 4)
        self.assertEqual(
            post_json(self.client, url, {"status": "bogus"}).status_code, 400
        )

    def test_cancel_warns_when_book_deleted(self):
        order = make_order(book=None, quantity=2, status=Order.Status.PLACED)
        url = reverse("admin-api-order-transition", args=[order.pk])
        self.client.force_login(self.staff)
        response = post_json(self.client, url, {"status": "cancelled"})
        self.assertEqual(response.status_code, 200)
        warnings = response.json()["warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertIn("skipped restock for 1 line item(s)", warnings[0])
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)

    def test_bulk_transition_partial_results_and_restock(self):
        book = make_book("Bulk Book", stock=10)
        first = make_order(
            book=book,
            quantity=2,
            status=Order.Status.PLACED,
            total="40.00",
            decrement_stock=True,
        )
        second = make_order(
            book=book,
            quantity=1,
            status=Order.Status.PLACED,
            total="20.00",
            decrement_stock=True,
        )
        fulfilled = make_order(
            book=book,
            quantity=1,
            status=Order.Status.FULFILLED,
            total="20.00",
        )
        book.refresh_from_db()
        self.assertEqual(book.stock, 7)
        self.client.force_login(self.staff)
        response = post_json(
            self.client,
            self.bulk_url,
            {
                "ids": [first.pk, second.pk, fulfilled.pk, 999999],
                "status": "cancelled",
            },
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["updated"], 2)
        self.assertEqual(len(data["errors"]), 2)
        by_id = {row["id"]: row for row in data["results"]}
        self.assertTrue(by_id[first.pk]["ok"])
        self.assertTrue(by_id[second.pk]["ok"])
        self.assertFalse(by_id[fulfilled.pk]["ok"])
        self.assertFalse(by_id[999999]["ok"])
        book.refresh_from_db()
        self.assertEqual(book.stock, 10)
        first.refresh_from_db()
        self.assertEqual(first.status, Order.Status.CANCELLED)

        self.assertEqual(
            post_json(self.client, self.bulk_url, {"ids": [first.pk], "status": "bogus"}).status_code,
            400,
        )
        self.assertEqual(
            post_json(self.client, self.bulk_url, {"ids": [], "status": "placed"}).status_code,
            400,
        )

    def test_transition_permission_and_delete_superuser_only(self):
        self.client.force_login(self.viewer)
        response = post_json(self.client, self.transition_url, {"status": "cancelled"})
        self.assertEqual(response.status_code, 403)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PLACED)

        order_admin = grant_perms(
            make_staff("orderadmin"),
            "orders.view_order",
            "orders.change_order",
            "orders.delete_order",
        )
        self.client.force_login(order_admin)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 403)
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 200)
        self.assertFalse(Order.objects.filter(pk=self.order.pk).exists())


class ReviewApiTests(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.staff = add_group(make_staff("staff"), "Catalog & Orders Staff")
        self.viewer = grant_perms(make_staff("viewer"), "reviews.view_review")
        self.book = make_book("Reviewed Book")
        self.users = [
            make_customer("reader1"),
            make_customer("reader2"),
            make_customer("reader3"),
        ]
        now = timezone.now()
        self.pending = make_review(
            self.book, self.users[0], status=ReviewStatus.PENDING, rating=5
        )
        self.published = make_review(
            self.book, self.users[1], status=ReviewStatus.PUBLISHED, rating=4
        )
        self.rejected = make_review(
            self.book, self.users[2], status=ReviewStatus.REJECTED, rating=1
        )
        Review.objects.filter(pk=self.pending.pk).update(
            created_at=now - timedelta(minutes=3)
        )
        Review.objects.filter(pk=self.published.pk).update(
            created_at=now - timedelta(minutes=2)
        )
        Review.objects.filter(pk=self.rejected.pk).update(
            created_at=now - timedelta(minutes=1)
        )
        self.list_url = reverse("admin-api-reviews")
        self.detail_url = reverse("admin-api-review-detail", args=[self.published.pk])
        self.moderate_url = reverse(
            "admin-api-review-moderate", args=[self.pending.pk]
        )
        self.bulk_url = reverse("admin-api-reviews-bulk")

    def test_list_pending_first_filters_search_and_sort(self):
        self.client.force_login(self.staff)
        data = self.client.get(self.list_url).json()
        self.assertEqual(
            [row["id"] for row in data["results"]],
            [self.pending.pk, self.published.pk, self.rejected.pk],
        )
        row = data["results"][1]
        self.assertEqual(row["book"]["title"], "Reviewed Book")
        self.assertEqual(row["user"]["username"], "reader2")
        self.assertEqual(row["helpfulCount"], 0)
        self.assertIn("moderationReason", row)

        data = self.client.get(self.list_url, {"sort": "-created_at"}).json()
        self.assertEqual(data["results"][0]["id"], self.rejected.pk)

        self.assertEqual(
            self.client.get(self.list_url, {"status": "pending"}).json()["count"], 1
        )
        self.assertEqual(
            self.client.get(self.list_url, {"rating": 4}).json()["count"], 1
        )
        self.assertEqual(
            self.client.get(self.list_url, {"search": "reader3"}).json()["count"], 1
        )
        self.assertEqual(
            self.client.get(self.list_url, {"search": "Reviewed Book"}).json()["count"],
            3,
        )
        for params in (
            {"status": "bogus"},
            {"rating": 9},
            {"rating": "x"},
            {"sort": "bogus"},
            {"verified_purchase": "maybe"},
        ):
            self.assertEqual(self.client.get(self.list_url, params).status_code, 400)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_detail_helpful_votes_and_patch(self):
        ReviewHelpfulVote.objects.create(review=self.published, user=self.users[0])
        ReviewHelpfulVote.objects.create(review=self.published, user=self.users[2])
        self.client.force_login(self.staff)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        review = response.json()["review"]
        self.assertEqual(review["helpfulCount"], 2)
        self.assertEqual(len(review["helpfulVotes"]), 2)
        self.assertEqual(
            {vote["user"]["username"] for vote in review["helpfulVotes"]},
            {"reader1", "reader3"},
        )

        before = self.published.updated_at
        response = patch_json(
            self.client,
            self.detail_url,
            {"rating": 3, "title": "Edited", "body": "Edited body text."},
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.published.refresh_from_db()
        self.assertEqual(self.published.rating, 3)
        self.assertEqual(self.published.title, "Edited")
        self.assertGreaterEqual(self.published.updated_at, before)
        self.assertTrue(
            LogEntry.objects.filter(
                content_type__app_label="reviews",
                object_id=str(self.published.pk),
                action_flag=CHANGE,
            ).exists()
        )

        response = patch_json(self.client, self.detail_url, {"rating": 6})
        self.assertEqual(response.status_code, 400)
        self.assertIn("rating", response.json()["fields"])
        response = patch_json(self.client, self.detail_url, {"title": "x" * 200})
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.json()["fields"])

        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)
        self.assertEqual(
            patch_json(self.client, self.detail_url, {"title": "Nope"}).status_code,
            403,
        )

    def test_moderation_single_bulk_audit_and_aggregates(self):
        self.client.force_login(self.staff)
        before = self.pending.updated_at
        response = post_json(self.client, self.moderate_url, {"action": "publish"})
        self.assertEqual(response.status_code, 200, response.content)
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, ReviewStatus.PUBLISHED)
        self.assertGreaterEqual(self.pending.updated_at, before)
        entry = LogEntry.objects.filter(
            content_type__app_label="reviews", object_id=str(self.pending.pk)
        ).first()
        self.assertEqual(entry.user, self.staff)
        self.assertIn("Publish reviews", entry.change_message)

        response = post_json(
            self.client,
            self.bulk_url,
            {"action": "reject", "ids": [self.published.pk, self.pending.pk]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["updated"], 2)
        self.published.refresh_from_db()
        self.pending.refresh_from_db()
        self.assertEqual(self.published.status, ReviewStatus.REJECTED)
        self.assertEqual(self.pending.status, ReviewStatus.REJECTED)

        response = post_json(
            self.client, self.bulk_url, {"action": "pending", "ids": [self.published.pk]}
        )
        self.assertEqual(response.status_code, 200)
        self.published.refresh_from_db()
        self.assertEqual(self.published.status, ReviewStatus.PENDING)

        for url, payload in (
            (self.moderate_url, {"action": "bogus"}),
            (self.bulk_url, {"action": "bogus", "ids": [self.published.pk]}),
            (self.bulk_url, {"action": "publish", "ids": []}),
        ):
            self.assertEqual(post_json(self.client, url, payload).status_code, 400)
        missing = reverse("admin-api-review-moderate", args=[999999])
        self.assertEqual(
            post_json(self.client, missing, {"action": "publish"}).status_code, 404
        )

        # Moderation updates the public rating aggregate immediately.
        aggregate_book = make_book("Aggregate Book")
        review = make_review(
            aggregate_book,
            make_customer("aggregate-reader"),
            status=ReviewStatus.PUBLISHED,
            rating=5,
        )
        self.assertEqual(book_rating(aggregate_book)["averageRating"], 5.0)
        url = reverse("admin-api-review-moderate", args=[review.pk])
        response = post_json(self.client, url, {"action": "reject"})
        self.assertEqual(response.status_code, 200)
        after = book_rating(aggregate_book)
        self.assertIsNone(after["averageRating"])
        self.assertEqual(after["totalReviews"], 0)

    def test_moderation_requires_change_permission(self):
        self.client.force_login(self.viewer)
        response = post_json(self.client, self.moderate_url, {"action": "publish"})
        self.assertEqual(response.status_code, 403)
        response = post_json(
            self.client,
            self.bulk_url,
            {"action": "reject", "ids": [self.published.pk]},
        )
        self.assertEqual(response.status_code, 403)
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, ReviewStatus.PENDING)

    def test_delete_review_superuser_only(self):
        review_admin = grant_perms(
            make_staff("reviewadmin"),
            "reviews.view_review",
            "reviews.change_review",
            "reviews.delete_review",
        )
        self.client.force_login(review_admin)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 403)
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 200)
        self.assertFalse(Review.objects.filter(pk=self.published.pk).exists())

    def test_helpful_votes_list_and_permissions(self):
        ReviewHelpfulVote.objects.create(review=self.published, user=self.users[0])
        url = reverse("admin-api-helpful-votes")
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(url).status_code, 403)
        votes_viewer = grant_perms(
            make_staff("votes", "reviews.view_reviewhelpfulvote")
        )
        self.client.force_login(votes_viewer)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["user"]["username"], "reader1")
        self.assertEqual(data["results"][0]["review"]["id"], self.published.pk)
        self.assertEqual(
            self.client.get(url, {"search": str(self.published.pk)}).json()["count"],
            1,
        )
