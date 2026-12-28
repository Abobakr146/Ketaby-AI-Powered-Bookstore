"""Tests for AI review summaries + Amazon-style keyword themes."""

from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Book
from apps.graphql.api import schema
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

REVIEW_SUMMARY = """
query($bookId: UUID!) {
  reviewSummary(bookId: $bookId) {
    summary
    source
    reviewCount
    totalReviews
    averageRating
    generatedAt
    keywords {
      label
      sentiment
      mentionCount
      reviewIds
    }
  }
}
"""


class FakeLLMClient:
    """Minimal stand-in for ai_features.llm.client.LLMClient."""

    def __init__(self, draft=None, exc=None):
        self.draft = draft
        self.exc = exc
        self.calls = []

    def generate_structured(self, messages, schema_cls, **options):
        self.calls.append(
            {"messages": messages, "schema": schema_cls, "options": options}
        )
        if self.exc is not None:
            raise self.exc
        return SimpleNamespace(data=self.draft)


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


def run(query, variables=None):
    return schema.execute(
        query, variables=variables or {}, context=SimpleNamespace(user=None)
    )


def make_review(book, username, rating, title, body, *, status=ReviewStatus.PUBLISHED):
    return Review.objects.create(
        book=book,
        user=make_user(username),
        rating=rating,
        title=title,
        body=body,
        status=status,
    )


class ReviewSummaryTests(TestCase):
    def setUp(self):
        cache.clear()
        from apps.reviews.summary import _ensure_repo_root_on_path

        _ensure_repo_root_on_path()
        self.book = make_book(title="Bright Pages")
        self.addCleanup(cache.clear)

    def test_no_reviews_returns_null_without_calling_llm(self):
        with patch("ai_features.llm.client.get_llm_client") as get_client:
            result = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})
        self.assertIsNone(result.errors)
        self.assertIsNone(result.data["reviewSummary"])
        get_client.assert_not_called()

    def test_pending_and_rejected_reviews_are_never_summarized(self):
        make_review(
            self.book,
            "pending",
            5,
            "Pending title",
            "A pending review body.",
            status=ReviewStatus.PENDING,
        )
        make_review(
            self.book,
            "rejected",
            1,
            "Rejected title",
            "A rejected review body.",
            status=ReviewStatus.REJECTED,
        )
        result = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})
        self.assertIsNone(result.errors)
        self.assertIsNone(result.data["reviewSummary"])

    def test_unknown_or_unpublished_book_returns_book_not_found(self):
        draft = make_book(title="Draft Book", status="draft")
        for book_id in (str(draft.id), "00000000-0000-4000-8000-000000000000"):
            result = run(REVIEW_SUMMARY, {"bookId": book_id})
            self.assertIsNotNone(result.errors)
            self.assertEqual(
                result.errors[0].extensions["code"], "BOOK_NOT_FOUND"
            )

    def test_ai_summary_maps_structured_output_and_keyword_review_ids(self):
        base = timezone.now() - timedelta(days=3)
        r1 = make_review(
            self.book,
            "r1",
            5,
            "Clear explanations",
            "The explanations are clear and the examples are practical.",
        )
        r2 = make_review(
            self.book,
            "r2",
            4,
            "Practical examples",
            "Practical examples throughout, though a few chapters are dense.",
        )
        r3 = make_review(
            self.book,
            "r3",
            2,
            "Slow pacing",
            "The pacing felt slow and dense.",
        )
        # Pin timestamps so newest-first prompt numbering is deterministic:
        # index 1 = r3, index 2 = r2, index 3 = r1.
        for offset, review in enumerate((r1, r2, r3)):
            Review.objects.filter(pk=review.pk).update(
                created_at=base + timedelta(days=offset)
            )

        from ai_features.reviews_summary.schemas import KeywordDraft, SummaryDraft

        draft = SummaryDraft(
            summary=(
                "Readers appreciate the clear explanations and practical "
                "examples, though some find the pacing slow and dense."
            ),
            keywords=[
                KeywordDraft(
                    label="**Clear explanations**",
                    sentiment="positive",
                    review_indices=[2, 3],
                ),
                KeywordDraft(
                    label="slow pacing",
                    sentiment="negative",
                    review_indices=[1],
                ),
                KeywordDraft(
                    label="bogus theme",
                    sentiment="neutral",
                    review_indices=[99],
                ),
            ],
        )
        fake = FakeLLMClient(draft=draft)

        with patch(
            "ai_features.llm.client.get_llm_client", return_value=fake
        ):
            result = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})

        self.assertIsNone(result.errors)
        payload = result.data["reviewSummary"]
        self.assertEqual(payload["source"], "ai")
        self.assertIn("practical examples", payload["summary"])
        self.assertEqual(payload["reviewCount"], 3)
        self.assertEqual(payload["totalReviews"], 3)
        self.assertAlmostEqual(payload["averageRating"], 3.67, places=2)
        self.assertIsNotNone(payload["generatedAt"])

        self.assertEqual(
            [kw["label"] for kw in payload["keywords"]],
            ["Clear explanations", "slow pacing"],
        )
        clear_kw, slow_kw = payload["keywords"]
        self.assertEqual(clear_kw["sentiment"], "positive")
        self.assertEqual(clear_kw["mentionCount"], 2)
        self.assertEqual(
            {str(rid) for rid in clear_kw["reviewIds"]},
            {str(r1.id), str(r2.id)},
        )
        self.assertEqual(slow_kw["sentiment"], "negative")
        self.assertEqual(slow_kw["mentionCount"], 1)
        self.assertEqual(
            {str(rid) for rid in slow_kw["reviewIds"]}, {str(r3.id)}
        )

        self.assertEqual(len(fake.calls), 1)
        call = fake.calls[0]
        self.assertEqual(call["options"]["temperature"], 0.2)
        self.assertEqual(call["schema"].__name__, "SummaryDraft")
        prompt_text = "\n".join(m["content"] for m in call["messages"])
        self.assertIn("Bright Pages", prompt_text)
        self.assertIn("The pacing felt slow and dense.", prompt_text)

    def test_pending_review_text_is_excluded_from_llm_prompt(self):
        make_review(
            self.book,
            "pub",
            5,
            "Published headline",
            "A published review body.",
        )
        make_review(
            self.book,
            "mod",
            1,
            "Hidden headline",
            "Secret pending review text.",
            status=ReviewStatus.PENDING,
        )

        from ai_features.reviews_summary.schemas import SummaryDraft

        fake = FakeLLMClient(
            draft=SummaryDraft(summary="A fair summary of the review.", keywords=[])
        )
        with patch(
            "ai_features.llm.client.get_llm_client", return_value=fake
        ):
            result = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})
        self.assertIsNone(result.errors)
        prompt_text = "\n".join(
            m["content"] for m in fake.calls[0]["messages"]
        )
        self.assertIn("Published headline", prompt_text)
        self.assertNotIn("Secret pending review text.", prompt_text)
        # No valid keywords from the model -> deterministic keyword fallback.
        self.assertEqual(result.data["reviewSummary"]["source"], "ai")
        self.assertTrue(result.data["reviewSummary"]["keywords"])

    def test_summary_is_cached_and_invalidated_when_reviews_change(self):
        make_review(
            self.book,
            "r1",
            5,
            "A clear structure",
            "The structure is clear and helpful.",
        )

        from ai_features.reviews_summary.schemas import KeywordDraft, SummaryDraft

        draft = SummaryDraft(
            summary="Readers find the structure clear.",
            keywords=[
                KeywordDraft(
                    label="clear structure",
                    sentiment="positive",
                    review_indices=[1],
                )
            ],
        )
        fake = FakeLLMClient(draft=draft)
        with patch(
            "ai_features.llm.client.get_llm_client", return_value=fake
        ):
            first = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})
            second = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})

        self.assertIsNone(first.errors)
        self.assertIsNone(second.errors)
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(
            first.data["reviewSummary"]["summary"],
            second.data["reviewSummary"]["summary"],
        )

        # Adding a published review changes the fingerprint -> regenerate.
        make_review(
            self.book,
            "r2",
            4,
            "Another review",
            "A useful second opinion.",
        )
        with patch(
            "ai_features.llm.client.get_llm_client", return_value=fake
        ):
            third = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})
        self.assertIsNone(third.errors)
        self.assertEqual(len(fake.calls), 2)
        self.assertEqual(third.data["reviewSummary"]["reviewCount"], 2)
        self.assertEqual(third.data["reviewSummary"]["totalReviews"], 2)
        self.assertTrue(third.data["reviewSummary"]["keywords"][0]["reviewIds"])

    def test_llm_failure_returns_extractive_fallback_summary(self):
        r1 = make_review(
            self.book,
            "r1",
            5,
            "Clear structure",
            "The structure is excellent and the practical examples are useful.",
        )
        r2 = make_review(
            self.book,
            "r2",
            4,
            "Practical examples",
            "Loved the practical examples and clear structure throughout.",
        )
        r3 = make_review(
            self.book,
            "r3",
            2,
            "Dense examples",
            "The examples are useful but the structure feels slow.",
        )

        with patch(
            "ai_features.llm.client.get_llm_client",
            side_effect=RuntimeError("LLM unavailable"),
        ):
            result = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})

        self.assertIsNone(result.errors)
        payload = result.data["reviewSummary"]
        self.assertEqual(payload["source"], "fallback")
        self.assertEqual(payload["reviewCount"], 3)
        self.assertEqual(payload["totalReviews"], 3)
        self.assertIn("out of 5", payload["summary"])
        self.assertIn("mixed", payload["summary"].lower())
        self.assertTrue(payload["keywords"])

        labels = {kw["label"] for kw in payload["keywords"]}
        self.assertIn("structure", labels)
        self.assertIn("examples", labels)

        valid_ids = {str(r1.id), str(r2.id), str(r3.id)}
        for keyword in payload["keywords"]:
            self.assertGreaterEqual(keyword["mentionCount"], 1)
            self.assertEqual(
                keyword["mentionCount"], len(keyword["reviewIds"])
            )
            self.assertTrue(set(keyword["reviewIds"]).issubset(valid_ids))

    def test_summaries_can_be_disabled_by_setting(self):
        make_review(
            self.book,
            "r1",
            5,
            "Great read",
            "A thoughtful and rewarding book.",
        )
        with self.settings(REVIEW_SUMMARIES_ENABLED=False), patch(
            "ai_features.llm.client.get_llm_client"
        ) as get_client:
            result = run(REVIEW_SUMMARY, {"bookId": str(self.book.id)})
        self.assertIsNone(result.errors)
        self.assertIsNone(result.data["reviewSummary"])
        get_client.assert_not_called()
