"""Tests for the Ketaby-only review system.

Covers: auth gating, rating/body validation, one review per user per book,
verified-purchase detection, owner-only edit/delete, moderation reporting,
Ketaby-only rating aggregates (no imported fallback ratings), and public
author privacy (no reviewer email exposed).
"""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Book
from apps.graphql.api import schema
from apps.orders.models import Order, OrderItem
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote

CREATE = """
mutation($bookId: UUID!, $rating: Int!, $title: String, $body: String) {
  createReview(bookId: $bookId, rating: $rating, title: $title, body: $body) {
    review {
      id rating title body status verifiedPurchase createdAt
      user { id username firstName lastName }
    }
  }
}
"""

PRIVATE_AUTHOR_EMAIL = """
query($bookId: UUID!) {
  bookReviews(bookId: $bookId) { user { email } }
}
"""

UPDATE = """
mutation($reviewId: ID!, $rating: Int!, $title: String, $body: String) {
  updateReview(reviewId: $reviewId, rating: $rating, title: $title, body: $body) {
    review { id rating title body }
  }
}
"""

DELETE = "mutation($reviewId: ID!) { deleteReview(reviewId: $reviewId) { ok } }"
REPORT = "mutation($reviewId: ID!) { reportReview(reviewId: $reviewId) { ok } }"
TOGGLE_HELPFUL = """
mutation($reviewId: ID!) {
  toggleReviewHelpful(reviewId: $reviewId) {
    ok helpfulCount markedHelpful
  }
}
"""

BOOK_REVIEWS = """
query($bookId: UUID!, $rating: Int, $sort: String) {
  bookReviews(bookId: $bookId, rating: $rating, sort: $sort) {
    id rating body status verifiedPurchase helpfulCount viewerMarkedHelpful
    user { id username }
  }
}
"""

BOOK_RATINGS = """
query($id: UUID!) {
  book(id: $id) {
    averageRating totalReviews
    ratingSummary { average total distribution }
  }
}
"""

MY_REVIEWS = """
query {
  myReviews { id rating body status book { id title } }
}
"""


def make_user(username="reader"):
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password="pass12345"
    )


def make_book(**kwargs):
    defaults = {
        "title": "Test Book",
        "stock": 10,
        "price": Decimal("100.00"),
        "status": "published",
    }
    defaults.update(kwargs)
    return Book.objects.create(**defaults)


def run(query, variables=None, user=None):
    return schema.execute(
        query, variables=variables or {}, context=SimpleNamespace(user=user)
    )


APPROVED = {"decision": "APPROVE", "decision_reason": "No harmful signals detected"}


def approve_moderation():
    """Patch the AI moderation backend to approve content."""
    return patch(
        "apps.reviews.moderation._invoke_moderation_backend",
        return_value=APPROVED,
    )


class ReviewValidationTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.book = make_book()
        patcher = approve_moderation()
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_create_review_requires_sign_in(self):
        result = run(
            CREATE,
            {"bookId": str(self.book.id), "rating": 4, "body": "A solid read indeed."},
        )
        self.assertIsNotNone(result.errors)
        self.assertEqual(Review.objects.count(), 0)

    def test_create_review_success_and_no_email_leak(self):
        result = run(
            CREATE,
            {
                "bookId": str(self.book.id),
                "rating": 4,
                "title": "Worth a look",
                "body": "Thoughtful and well structured throughout.",
            },
            user=self.user,
        )
        self.assertIsNone(result.errors)
        review = result.data["createReview"]["review"]
        self.assertEqual(review["rating"], 4)
        self.assertEqual(review["status"], "PUBLISHED")
        self.assertFalse(review["verifiedPurchase"])
        self.assertNotIn("email", review["user"])
        email_probe = run(
            PRIVATE_AUTHOR_EMAIL, {"bookId": str(self.book.id)}, user=self.user
        )
        self.assertIsNotNone(email_probe.errors)
        self.assertIn("email", email_probe.errors[0].message)

    def test_rating_bounds_enforced_by_api_and_db(self):
        for rating in (0, 6):
            result = run(
                CREATE,
                {"bookId": str(self.book.id), "rating": rating, "body": "Long enough body text."},
                user=self.user,
            )
            self.assertIsNotNone(result.errors)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Review.objects.create(
                    book=self.book, user=self.user, rating=9, body="Too high"
                )

    def test_body_length_is_enforced(self):
        for body in ("", "short", "x" * 2001):
            result = run(
                CREATE,
                {"bookId": str(self.book.id), "rating": 5, "body": body},
                user=self.user,
            )
            self.assertIsNotNone(result.errors)

    def test_one_review_per_user_per_book(self):
        variables = {
            "bookId": str(self.book.id),
            "rating": 5,
            "body": "A first thoughtful review of this book.",
        }
        first = run(CREATE, variables, user=self.user)
        self.assertIsNone(first.errors)
        second = run(CREATE, variables, user=self.user)
        self.assertIsNotNone(second.errors)
        self.assertEqual(Review.objects.filter(user=self.user, book=self.book).count(), 1)

        other = make_user("other")
        third = run(CREATE, variables, user=other)
        self.assertIsNone(third.errors)

    def test_verified_purchase_requires_an_order(self):
        order = Order.objects.create(
            user=self.user,
            email=self.user.email,
            first_name="Ada",
            last_name="Lovelace",
            street="1 Book St",
            city="Cairo",
            postal_code="12345",
            subtotal=Decimal("100.00"),
            total_price=Decimal("100.00"),
        )
        OrderItem.objects.create(
            order=order, book=self.book, quantity=1, unit_price=Decimal("100.00")
        )
        result = run(
            CREATE,
            {"bookId": str(self.book.id), "rating": 5, "body": "Bought and loved it."},
            user=self.user,
        )
        self.assertIsNone(result.errors)
        self.assertTrue(result.data["createReview"]["review"]["verifiedPurchase"])

    def test_update_and_delete_are_owner_only(self):
        created = run(
            CREATE,
            {"bookId": str(self.book.id), "rating": 5, "body": "Initial review text."},
            user=self.user,
        )
        review_id = created.data["createReview"]["review"]["id"]
        stranger = make_user("stranger")

        self.assertIsNotNone(
            run(
                UPDATE,
                {"reviewId": review_id, "rating": 1, "body": "Hijacked review text."},
                user=stranger,
            ).errors
        )
        stranger_delete = run(DELETE, {"reviewId": review_id}, user=stranger)
        self.assertIsNone(stranger_delete.errors)
        self.assertFalse(stranger_delete.data["deleteReview"]["ok"])
        self.assertEqual(Review.objects.filter(id=review_id).count(), 1)

        updated = run(
            UPDATE,
            {"reviewId": review_id, "rating": 3, "body": "Revised after a second read."},
            user=self.user,
        )
        self.assertIsNone(updated.errors)
        self.assertEqual(updated.data["updateReview"]["review"]["rating"], 3)

        self.assertIsNone(run(DELETE, {"reviewId": review_id}, user=self.user).errors)
        self.assertEqual(Review.objects.count(), 0)

    def test_report_moves_review_to_moderation_queue(self):
        created = run(
            CREATE,
            {"bookId": str(self.book.id), "rating": 5, "body": "Initial review text."},
            user=self.user,
        )
        review_id = created.data["createReview"]["review"]["id"]
        result = run(REPORT, {"reviewId": review_id}, user=make_user("reporter"))
        self.assertIsNone(result.errors)
        self.assertTrue(result.data["reportReview"]["ok"])
        reported = Review.objects.get(id=review_id)
        self.assertEqual(reported.status, ReviewStatus.PENDING)
        self.assertEqual(reported.moderation_reason, "Reported by a reader")


class ReviewModerationTests(TestCase):
    """Automatic moderation from ai_features/comments_moderation."""

    def setUp(self):
        self.user = make_user()
        self.book = make_book()

    def create_review(self, body="A thoughtful review of this book."):
        return run(
            CREATE,
            {"bookId": str(self.book.id), "rating": 4, "body": body},
            user=self.user,
        )

    def test_approve_publishes_and_records_reason(self):
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            return_value=APPROVED,
        ) as backend:
            result = self.create_review()
        self.assertIsNone(result.errors)
        self.assertEqual(result.data["createReview"]["review"]["status"], "PUBLISHED")
        backend.assert_called_once()
        self.assertIn("A thoughtful review of this book.", backend.call_args.args[0])
        review = Review.objects.get()
        self.assertEqual(review.status, ReviewStatus.PUBLISHED)
        self.assertEqual(review.moderation_reason, "No harmful signals detected")

    def test_review_decision_queues_for_manual_moderation(self):
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            return_value={"decision": "REVIEW", "decision_reason": "Spam detected"},
        ):
            result = self.create_review()
        self.assertIsNone(result.errors)
        self.assertEqual(result.data["createReview"]["review"]["status"], "PENDING")
        review = Review.objects.get()
        self.assertEqual(review.status, ReviewStatus.PENDING)
        self.assertEqual(review.moderation_reason, "Spam detected")
        listed = run(BOOK_REVIEWS, {"bookId": str(self.book.id)})
        self.assertEqual(listed.data["bookReviews"], [])

    def test_reject_decision_hides_review(self):
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            return_value={
                "decision": "REJECT",
                "decision_reason": "Strong harmful signals with endorsement",
            },
        ):
            result = self.create_review("Some abusive content that must be rejected.")
        self.assertIsNone(result.errors)
        self.assertEqual(result.data["createReview"]["review"]["status"], "REJECTED")
        review = Review.objects.get()
        self.assertEqual(review.status, ReviewStatus.REJECTED)
        self.assertEqual(
            review.moderation_reason, "Strong harmful signals with endorsement"
        )
        ratings = run(BOOK_RATINGS, {"id": str(self.book.id)}).data["book"]
        self.assertEqual(ratings["totalReviews"], 0)

    def test_backend_failure_fails_closed_to_pending(self):
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            side_effect=RuntimeError("moderation down"),
        ):
            result = self.create_review()
        self.assertIsNone(result.errors)
        review = Review.objects.get()
        self.assertEqual(review.status, ReviewStatus.PENDING)
        self.assertEqual(
            review.moderation_reason, "Automatic moderation unavailable (RuntimeError)"
        )

    def test_unknown_decision_fails_closed_to_pending(self):
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            return_value={"decision": "MAYBE", "decision_reason": ""},
        ):
            result = self.create_review()
        self.assertIsNone(result.errors)
        review = Review.objects.get()
        self.assertEqual(review.status, ReviewStatus.PENDING)
        self.assertEqual(review.moderation_reason, "Unexpected moderation decision")

    def test_edit_re_runs_moderation_only_when_content_changes(self):
        with approve_moderation():
            created = self.create_review()
        review_id = created.data["createReview"]["review"]["id"]
        review = Review.objects.get(id=review_id)

        # Rating-only edits keep the existing moderation outcome.
        Review.objects.filter(id=review_id).update(
            status=ReviewStatus.PENDING, moderation_reason="Reported by reader"
        )
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            return_value={"decision": "REJECT", "decision_reason": "Should not run"},
        ) as backend:
            result = run(
                UPDATE,
                {
                    "reviewId": review_id,
                    "rating": 2,
                    "title": review.title,
                    "body": review.body,
                },
                user=self.user,
            )
        self.assertIsNone(result.errors)
        backend.assert_not_called()
        review.refresh_from_db()
        self.assertEqual(review.status, ReviewStatus.PENDING)
        self.assertEqual(review.moderation_reason, "Reported by reader")

        # Editing the text re-screens it and can move it back to published.
        with patch(
            "apps.reviews.moderation._invoke_moderation_backend",
            return_value=APPROVED,
        ) as backend:
            result = run(
                UPDATE,
                {
                    "reviewId": review_id,
                    "rating": 5,
                    "title": "Revised headline",
                    "body": "A much clearer reflection after a second read.",
                },
                user=self.user,
            )
        self.assertIsNone(result.errors)
        backend.assert_called_once()
        review.refresh_from_db()
        self.assertEqual(review.status, ReviewStatus.PUBLISHED)
        self.assertEqual(review.moderation_reason, "No harmful signals detected")

    def test_moderation_can_be_disabled_by_setting(self):
        with self.settings(REVIEW_MODERATION_ENABLED=False), patch(
            "apps.reviews.moderation._invoke_moderation_backend"
        ) as backend:
            result = self.create_review()
        self.assertIsNone(result.errors)
        backend.assert_not_called()
        review = Review.objects.get()
        self.assertEqual(review.status, ReviewStatus.PUBLISHED)
        self.assertEqual(review.moderation_reason, "Automatic moderation disabled")

    def test_remote_backend_module_is_discoverable(self):
        from apps.reviews.moderation import _load_backend

        backend = _load_backend()
        self.assertTrue(callable(backend))

    def test_spam_text_decision_flows_through_remote_rule_detector(self):
        # The remote service fails closed without its ML deps, but its pure
        # helpers are usable directly once imported through the same path.
        from apps.reviews.moderation import _ensure_repo_root_on_path

        _ensure_repo_root_on_path()
        from ai_features.comments_moderation.src.spam_detector import detect_spam
        from ai_features.comments_moderation.src.decision_engine import (
            decide_moderation,
        )

        self.assertTrue(detect_spam("BUY NOW!!! CLICK HERE!!!"))
        decision = decide_moderation(
            is_spam=True,
            is_threat=False,
            general_scores={},
            hate_model_scores={},
            context={"stance": "NEUTRAL", "confidence": 0.95},
        )
        self.assertEqual(decision, {"decision": "REVIEW", "reason": "Spam detected"})


class ReviewAggregateTests(TestCase):
    def setUp(self):
        self.book = make_book(
            meta_data={
                "source_average_rating": 4.9,
                "source_num_ratings": 999,
            }
        )

    def test_rating_summary_uses_ketaby_reviews_only(self):
        self.assertIsNone(run(BOOK_RATINGS, {"id": str(self.book.id)}).errors)
        before = run(BOOK_RATINGS, {"id": str(self.book.id)}).data["book"]
        self.assertEqual(before["totalReviews"], 0)
        self.assertIsNone(before["averageRating"])
        self.assertEqual(before["ratingSummary"]["distribution"], [0, 0, 0, 0, 0])

        for username, rating in (("a", 5), ("b", 4), ("c", 4)):
            Review.objects.create(
                book=self.book,
                user=make_user(username),
                rating=rating,
                body="A reader review with enough characters.",
                status=ReviewStatus.PUBLISHED,
            )
        # Pending/rejected reviews must not affect aggregates or public lists.
        Review.objects.create(
            book=self.book,
            user=make_user("mod"),
            rating=1,
            body="A moderated reader review with enough characters.",
            status=ReviewStatus.PENDING,
        )

        after = run(BOOK_RATINGS, {"id": str(self.book.id)}).data["book"]
        self.assertEqual(after["totalReviews"], 3)
        self.assertAlmostEqual(after["averageRating"], 4.3333333, places=4)
        self.assertEqual(after["ratingSummary"]["distribution"], [0, 0, 0, 2, 1])
        self.assertEqual(sum(after["ratingSummary"]["distribution"]), 3)

        reviews = run(BOOK_REVIEWS, {"bookId": str(self.book.id)})
        self.assertIsNone(reviews.errors)
        self.assertEqual(len(reviews.data["bookReviews"]), 3)
        for rev in reviews.data["bookReviews"]:
            self.assertEqual(rev["status"], "PUBLISHED")

    def test_review_filter_and_sort(self):
        for username, rating in (("a", 5), ("b", 2), ("c", 5)):
            Review.objects.create(
                book=self.book,
                user=make_user(username),
                rating=rating,
                body="A reader review with enough characters.",
            )
        five_star = run(BOOK_REVIEWS, {"bookId": str(self.book.id), "rating": 5})
        self.assertEqual(len(five_star.data["bookReviews"]), 2)
        lowest = run(BOOK_REVIEWS, {"bookId": str(self.book.id), "sort": "lowest"})
        self.assertEqual(lowest.data["bookReviews"][0]["rating"], 2)

    def test_helpful_votes_and_sort(self):
        user_a, user_b = make_user("voter_a"), make_user("voter_b")
        reviews = []
        for username, rating in (("r1", 5), ("r2", 4)):
            reviews.append(
                Review.objects.create(
                    book=self.book,
                    user=make_user(username),
                    rating=rating,
                    body="A reader review with enough characters.",
                )
            )
        # Anonymous callers cannot vote.
        self.assertIsNotNone(
            run(TOGGLE_HELPFUL, {"reviewId": reviews[0].id}).errors
        )

        first = run(TOGGLE_HELPFUL, {"reviewId": reviews[0].id}, user=user_a)
        self.assertIsNone(first.errors)
        self.assertEqual(first.data["toggleReviewHelpful"]["helpfulCount"], 1)
        self.assertTrue(first.data["toggleReviewHelpful"]["markedHelpful"])

        second = run(TOGGLE_HELPFUL, {"reviewId": reviews[0].id}, user=user_b)
        self.assertEqual(second.data["toggleReviewHelpful"]["helpfulCount"], 2)

        listed = run(
            BOOK_REVIEWS,
            {"bookId": str(self.book.id), "sort": "helpful"},
            user=user_a,
        )
        self.assertIsNone(listed.errors)
        self.assertEqual(str(listed.data["bookReviews"][0]["id"]), str(reviews[0].id))
        self.assertEqual(listed.data["bookReviews"][0]["helpfulCount"], 2)
        self.assertTrue(listed.data["bookReviews"][0]["viewerMarkedHelpful"])
        self.assertFalse(listed.data["bookReviews"][1]["viewerMarkedHelpful"])

        untoggled = run(TOGGLE_HELPFUL, {"reviewId": reviews[0].id}, user=user_a)
        self.assertFalse(untoggled.data["toggleReviewHelpful"]["markedHelpful"])
        self.assertEqual(untoggled.data["toggleReviewHelpful"]["helpfulCount"], 1)
        self.assertEqual(ReviewHelpfulVote.objects.count(), 1)

    def test_my_reviews_includes_status(self):
        user = make_user("me")
        Review.objects.create(
            book=self.book,
            user=user,
            rating=4,
            body="A reader review with enough characters.",
            status=ReviewStatus.PENDING,
        )
        result = run(MY_REVIEWS, user=user)
        self.assertIsNone(result.errors)
        self.assertEqual(result.data["myReviews"][0]["status"], "PENDING")


# --- Admin moderation -------------------------------------------------------


class ReviewAdminModerationTests(TestCase):
    def setUp(self):
        self.book = make_book()
        self.superuser = User.objects.create_superuser(
            username="moderator", email="mod@example.com", password="secret12345"
        )
        self.client.force_login(self.superuser)
        self.changelist_url = reverse("admin:reviews_review_changelist")

    def make_review(self, username, status=ReviewStatus.PUBLISHED, rating=5):
        return Review.objects.create(
            book=self.book,
            user=make_user(username),
            rating=rating,
            body="A reader review with enough characters.",
            status=status,
        )

    def _post_action(self, action, reviews):
        return self.client.post(
            self.changelist_url,
            {"action": action, "_selected_action": [str(r.pk) for r in reviews]},
            follow=True,
        )

    def test_pending_queue_appears_first(self):
        published = self.make_review("pub")
        pending = self.make_review("pend", status=ReviewStatus.PENDING)
        response = self.client.get(self.changelist_url)
        self.assertEqual(response.status_code, 200)
        result = list(response.context["cl"].result_list)
        self.assertEqual([r.pk for r in result], [pending.pk, published.pk])

    def test_moderation_actions_update_status_and_updated_at(self):
        review = self.make_review("r1", status=ReviewStatus.PUBLISHED)
        before = review.updated_at
        response = self._post_action("reject_reviews", [review])
        self.assertEqual(response.status_code, 200)
        review.refresh_from_db()
        self.assertEqual(review.status, ReviewStatus.REJECTED)
        self.assertGreaterEqual(review.updated_at, before)

        self._post_action("mark_pending", [review])
        review.refresh_from_db()
        self.assertEqual(review.status, ReviewStatus.PENDING)
        self._post_action("publish_reviews", [review])
        review.refresh_from_db()
        self.assertEqual(review.status, ReviewStatus.PUBLISHED)

    def test_audit_log_records_moderator(self):
        from django.contrib.admin.models import CHANGE, LogEntry

        review = self.make_review("r2", status=ReviewStatus.PUBLISHED)
        self._post_action("reject_reviews", [review])
        entry = LogEntry.objects.get()
        self.assertEqual(entry.user, self.superuser)
        self.assertEqual(entry.action_flag, CHANGE)
        self.assertIn("Reject reviews", entry.change_message)

    def test_moderation_changes_book_rating_aggregates(self):
        review = self.make_review("r3", rating=1)
        self.assertAlmostEqual(
            run(BOOK_RATINGS, {"id": str(self.book.id)}).data["book"]["averageRating"],
            1.0,
        )
        self._post_action("reject_reviews", [review])
        self.assertIsNone(
            run(BOOK_RATINGS, {"id": str(self.book.id)}).data["book"]["averageRating"]
        )

    def test_moderator_without_change_permission_is_denied(self):
        staff = User.objects.create_user(
            username="viewer", email="viewer@example.com", password="secret12345",
            is_staff=True,
        )
        staff.user_permissions.add(Permission.objects.get(codename="view_review"))
        self.client.force_login(staff)
        review = self.make_review("r4")
        response = self._post_action("reject_reviews", [review])
        self.assertEqual(response.status_code, 403)
        review.refresh_from_db()
        self.assertEqual(review.status, ReviewStatus.PUBLISHED)

    def test_delete_restricted_to_superusers(self):
        from django.test import RequestFactory

        staff = User.objects.create_superuser(
            username="staff", email="staff@example.com", password="secret12345"
        )
        staff.is_superuser = False
        staff.save(update_fields=["is_superuser"])
        request = RequestFactory().get(self.changelist_url)
        request.user = staff
        self.assertFalse(admin.site._registry[Review].has_delete_permission(request))

