"""Tests for the recommendation + personalized preview Django integration."""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.accounts.enums import ReadingStatus
from apps.accounts.models import User, UserBook
from apps.cart.models import Cart, CartItem
from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Category
from apps.orders.models import Order, OrderItem
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review
from apps.graphql.api import schema
from apps.recommendations.data import load_reader_data
from apps.recommendations.preview import PreviewInputError
from apps.recommendations.service import RecommendationInputError


RECOMMENDATIONS_QUERY = """
query($limit: Int) {
  recommendations(limit: $limit) {
    userState
    algorithmVersion
    items {
      rank
      score
      source
      book { id title }
      reasons {
        reasonType
        contribution
        matchedTopics
        matchedRelatedSubjects
        matchedAuthors
        matchedGoals
        relatedBookTitle
        relatedInteractionTypes
        ratingScore
      }
    }
  }
}
"""

WHY_QUERY = """
query($bookId: UUID!) {
  whyRecommended(bookId: $bookId) {
    source
    explanation
    reasons { reasonType matchedTopics relatedBookTitle ratingScore }
    book { id title }
  }
}
"""

PREVIEW_QUERY = """
query($bookId: UUID!, $language: String) {
  personalizedPreview(bookId: $bookId, language: $language) {
    preview
    language
    book { id title }
  }
}
"""


def run_graphql(query, user=None, variables=None):
    return schema.execute(
        query,
        variables=variables or {},
        context=SimpleNamespace(user=user),
    )


class RecommendationIntegrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="reader",
            email="reader@example.com",
            password="secret12345",
            preferences=json.dumps(
                {
                    "language": "English",
                    "format": "Ebook",
                    "pace": "Unhurried",
                    "goalTarget": 20,
                    "preferredTopics": ["Thermal issues", "Machine tools"],
                    "favoriteAuthors": ["Ada Author"],
                    "goals": ["Apply thermal modelling at work"],
                }
            ),
        )
        self.other = User.objects.create_user(
            username="other", email="other@example.com", password="secret12345"
        )
        self.author = Author.objects.create(name="Ada Author")
        self.category = Category.objects.create(
            name="Thermal issues", slug="thermal-issues"
        )
        self.thermal = self._book(
            "Thermal Issues in Machine Tools",
            topics=["Thermal issues", "Machine tools"],
            related_subjects=["Manufacturing", "Metrology"],
        )
        self.thermal.author.add(self.author)
        self.thermal.category.add(self.category)
        self.additive = self._book(
            "Additive Manufacturing",
            topics=["Additive manufacturing"],
            related_subjects=["Materials"],
        )
        self.auto = self._book(
            "Automotive Production",
            topics=["Automotive engineering"],
            related_subjects=["Vehicles"],
        )
        self.draft = self._book(
            "Draft Thermal Book",
            topics=["Thermal issues"],
            status=BookStatus.DRAFT,
        )

    def _book(
        self,
        title,
        *,
        topics=None,
        related_subjects=None,
        status=BookStatus.PUBLISHED,
        **kwargs,
    ):
        meta = {
            "topics": topics or [],
            "related_subjects": related_subjects or [],
        }
        meta.update(kwargs.pop("meta_data", {}))
        return Book.objects.create(
            title=title,
            status=status,
            price=Decimal("100.00"),
            stock=10,
            meta_data=meta,
            **kwargs,
        )

    def tearDown(self):
        cache.clear()

    # --- Data bridge -----------------------------------------------------

    def test_reader_data_loads_preferences_shelf_reviews_orders_and_cart(self):
        UserBook.objects.create(
            user=self.user,
            book=self.additive,
            status=ReadingStatus.READ,
            rating=5,
        )
        Review.objects.create(
            user=self.user,
            book=self.thermal,
            rating=4,
            status=ReviewStatus.PUBLISHED,
        )
        order = Order.objects.create(
            user=self.user,
            email=self.user.email,
            first_name="Reader",
            last_name="One",
            status=Order.Status.PLACED,
        )
        OrderItem.objects.create(
            order=order, book=self.auto, quantity=1, unit_price=Decimal("100.00")
        )
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, book=self.draft, quantity=1)

        reader = load_reader_data(self.user)

        self.assertEqual(
            reader.user_schema.preferred_topics, ["Thermal issues", "Machine tools"]
        )
        self.assertEqual(reader.user_schema.favorite_authors, ["Ada Author"])
        self.assertEqual(reader.user_schema.goals, ["Apply thermal modelling at work"])

        additive_id = str(self.additive.pk)
        self.assertTrue(reader.states[additive_id].completed)
        self.assertEqual(reader.states[additive_id].rating, 5)
        self.assertTrue(reader.states[str(self.thermal.pk)].rating == 4)
        self.assertTrue(reader.states[str(self.auto.pk)].purchased)
        self.assertTrue(reader.states[str(self.draft.pk)].in_cart)
        interaction_types = {
            (item.book_id, item.interaction_type.value, item.rating_value)
            for item in reader.interactions
        }
        self.assertIn((additive_id, "completed", None), interaction_types)
        self.assertIn((additive_id, "rating", 5), interaction_types)
        self.assertIn((str(self.thermal.pk), "rating", 4), interaction_types)
        self.assertIn((str(self.auto.pk), "purchase", None), interaction_types)

    # --- Recommendations query ------------------------------------------

    def test_recommendations_require_sign_in(self):
        response = run_graphql(RECOMMENDATIONS_QUERY)
        self.assertEqual(
            response.errors[0].extensions["code"], "UNAUTHENTICATED"
        )

    def test_recommendations_prefer_stated_topics_and_skip_unpublished(self):
        response = run_graphql(
            RECOMMENDATIONS_QUERY,
            user=self.user,
            variables={"limit": 5},
        )
        self.assertIsNone(response.errors)
        payload = response.data["recommendations"]
        self.assertEqual(payload["algorithmVersion"], "v1.0")
        items = payload["items"]
        self.assertTrue(items)
        self.assertEqual(items[0]["book"]["id"], str(self.thermal.pk))
        self.assertEqual(items[0]["source"], "personalized")
        reasons = items[0]["reasons"]
        self.assertTrue(reasons)
        self.assertEqual(reasons[0]["reasonType"], "metadata_match")
        self.assertIn("Thermal issues", reasons[0]["matchedTopics"])
        returned_ids = [item["book"]["id"] for item in items]
        self.assertNotIn(str(self.draft.pk), returned_ids)

    def test_recommendations_exclude_owned_and_rated_books_after_refresh(self):
        first = run_graphql(
            RECOMMENDATIONS_QUERY,
            user=self.user,
            variables={"limit": 5},
        )
        self.assertEqual(
            first.data["recommendations"]["items"][0]["book"]["id"],
            str(self.thermal.pk),
        )

        # Adding the top recommendation to the shelf must refresh the cached
        # list (data fingerprint) and exclude it.
        UserBook.objects.create(
            user=self.user,
            book=self.thermal,
            status=ReadingStatus.READ,
            rating=5,
        )
        response = run_graphql(
            RECOMMENDATIONS_QUERY,
            user=self.user,
            variables={"limit": 5},
        )
        self.assertIsNone(response.errors)
        returned_ids = [
            item["book"]["id"]
            for item in response.data["recommendations"]["items"]
        ]
        self.assertNotIn(str(self.thermal.pk), returned_ids)
        self.assertIn(str(self.additive.pk), returned_ids)

    def test_invalid_limit_returns_bad_user_input(self):
        response = run_graphql(
            RECOMMENDATIONS_QUERY,
            user=self.user,
            variables={"limit": 0},
        )
        self.assertEqual(
            response.errors[0].extensions["code"], "BAD_USER_INPUT"
        )

    @override_settings(RECOMMENDATIONS_ENABLED=False)
    def test_disabled_recommendations_return_stable_error(self):
        response = run_graphql(RECOMMENDATIONS_QUERY, user=self.user)
        self.assertEqual(
            response.errors[0].extensions["code"], "RECOMMENDATIONS_UNAVAILABLE"
        )

    def test_engine_failure_returns_stable_error(self):
        with patch(
            "apps.recommendations.service._run_recommendation_engine",
            side_effect=RuntimeError("boom"),
        ):
            response = run_graphql(RECOMMENDATIONS_QUERY, user=self.user)
        self.assertEqual(
            response.errors[0].extensions["code"], "RECOMMENDATIONS_UNAVAILABLE"
        )

    # --- Why recommended -------------------------------------------------

    def test_why_recommended_returns_reasons_and_deterministic_fallback(self):
        with patch(
            "apps.recommendations.service._run_why_explanation",
            side_effect=RuntimeError("LLM not configured"),
        ):
            response = run_graphql(
                WHY_QUERY,
                user=self.user,
                variables={"bookId": str(self.thermal.pk)},
            )
        self.assertIsNone(response.errors)
        payload = response.data["whyRecommended"]
        self.assertEqual(payload["book"]["id"], str(self.thermal.pk))
        self.assertEqual(payload["source"], "personalized")
        self.assertIn("Thermal issues", payload["explanation"])
        self.assertTrue(payload["reasons"])

    def test_why_recommended_unknown_book_returns_not_found(self):
        response = run_graphql(
            WHY_QUERY,
            user=self.user,
            variables={"bookId": "00000000-0000-4000-8000-000000000000"},
        )
        self.assertEqual(
            response.errors[0].extensions["code"], "BOOK_NOT_FOUND"
        )

    # --- Personalized preview -------------------------------------------

    def test_personalized_preview_builds_context_and_returns_llm_text(self):
        UserBook.objects.create(
            user=self.user,
            book=self.additive,
            status=ReadingStatus.CURRENTLY_READING,
        )
        with patch(
            "apps.recommendations.preview._run_personalized_preview",
            return_value="A thoughtful preview written for you.",
        ) as mocked:
            response = run_graphql(
                PREVIEW_QUERY,
                user=self.user,
                variables={"bookId": str(self.thermal.pk)},
            )
        self.assertIsNone(response.errors)
        payload = response.data["personalizedPreview"]
        self.assertEqual(payload["preview"], "A thoughtful preview written for you.")
        self.assertEqual(payload["language"], "English")
        self.assertEqual(payload["book"]["id"], str(self.thermal.pk))

        args, kwargs = mocked.call_args
        preview_request = args[0]
        self.assertEqual(preview_request.book_title, self.thermal.title)
        self.assertEqual(preview_request.language, "English")
        self.assertIn(
            "Thermal issues", preview_request.reader_context.preferred_topics
        )
        self.assertTrue(preview_request.reader_context.books)
        self.assertEqual(kwargs["user_id"], str(self.user.pk))
        self.assertEqual(kwargs["book_id"], str(self.thermal.pk))

    def test_personalized_preview_honours_explicit_language(self):
        with patch(
            "apps.recommendations.preview._run_personalized_preview",
            return_value="معاينة",
        ) as mocked:
            response = run_graphql(
                PREVIEW_QUERY,
                user=self.user,
                variables={
                    "bookId": str(self.thermal.pk),
                    "language": "Arabic",
                },
            )
        self.assertIsNone(response.errors)
        self.assertEqual(
            response.data["personalizedPreview"]["language"], "Arabic"
        )
        self.assertEqual(mocked.call_args.args[0].language, "Arabic")

    def test_personalized_preview_unavailable_returns_stable_error(self):
        with patch(
            "apps.recommendations.preview._run_personalized_preview",
            side_effect=RuntimeError("LLM unavailable"),
        ):
            response = run_graphql(
                PREVIEW_QUERY,
                user=self.user,
                variables={"bookId": str(self.thermal.pk)},
            )
        self.assertEqual(
            response.errors[0].extensions["code"],
            "PERSONALIZED_PREVIEW_UNAVAILABLE",
        )

    def test_personalized_preview_requires_sign_in_and_known_book(self):
        guest = run_graphql(
            PREVIEW_QUERY, variables={"bookId": str(self.thermal.pk)}
        )
        self.assertEqual(guest.errors[0].extensions["code"], "UNAUTHENTICATED")

        missing = run_graphql(
            PREVIEW_QUERY,
            user=self.user,
            variables={"bookId": "00000000-0000-4000-8000-000000000000"},
        )
        self.assertEqual(missing.errors[0].extensions["code"], "BOOK_NOT_FOUND")

    def test_validation_helpers(self):
        with self.assertRaises(RecommendationInputError):
            from apps.recommendations.service import _validate_limit

            _validate_limit(-1)
        with self.assertRaises(PreviewInputError):
            from apps.recommendations.preview import (
                generate_personalized_preview,
            )

            generate_personalized_preview(
                self.user, self.thermal.pk, language="x" * 100
            )
