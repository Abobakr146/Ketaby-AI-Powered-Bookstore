"""Tests for the semantic-search GraphQL bridge."""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase

from apps.catalog.models import Book
from apps.graphql.api import schema

SEMANTIC_SEARCH = """
query($query: String!, $limit: Int, $threshold: Float) {
  semanticSearch(query: $query, limit: $limit, threshold: $threshold) {
    id
    title
  }
}
"""


def make_book(title, source_id, **kwargs):
    defaults = {
        "title": title,
        "stock": 10,
        "price": Decimal("100.00"),
        "status": "published",
        "meta_data": {"source_id": str(source_id), "source_prefix": "supabase"},
    }
    defaults.update(kwargs)
    return Book.objects.create(**defaults)


def run_semantic(query, variables=None):
    return schema.execute(
        SEMANTIC_SEARCH,
        variables={"query": query, **(variables or {})},
        context=SimpleNamespace(user=None),
    )


class SemanticSearchBridgeTests(TestCase):
    def setUp(self):
        self.automotive = make_book("Automotive Production", 78)
        self.additive = make_book("Additive Manufacturing", 74)
        self.thermal = make_book("Thermal Issues in Machine Tools", 71)
        self.unpublished = make_book(
            "Draft Thermal Book",
            72,
            status="draft",
        )

    def test_results_map_to_published_catalog_books_in_ranked_order(self):
        rows = [
            {
                "book_id": 74,
                "book_name": "Additive Manufacturing",
                "chunk_title": "Chunk 1",
                "chunk_text": "materials",
                "similarity": 0.82,
            },
            {
                "book_id": 78,
                "book_name": "Automotive Production",
                "chunk_title": "Chunk 2",
                "chunk_text": "vehicles",
                "similarity": 0.61,
            },
        ]
        with patch(
            "apps.catalog.services.semantic_search._run_semantic_search",
            return_value=rows,
        ) as mocked:
            response = run_semantic("lightweight materials", {"limit": 5})

        self.assertIsNone(response.errors)
        books = response.data["semanticSearch"]
        self.assertEqual(
            [book["id"] for book in books],
            [str(self.additive.id), str(self.automotive.id)],
        )
        mocked.assert_called_once_with("lightweight materials", 5, 0.30)

    def test_title_fallback_and_low_similarity_threshold_are_applied(self):
        rows = [
            {
                "book_id": 999,  # unknown source id -> fall back to title
                "book_name": "Thermal Issues in Machine Tools",
                "similarity": 0.72,
            },
            {
                "book_id": 74,
                "book_name": "Additive Manufacturing",
                "similarity": 0.20,  # below the default 0.30 threshold
            },
        ]
        with patch(
            "apps.catalog.services.semantic_search._run_semantic_search",
            return_value=rows,
        ):
            response = run_semantic("heat on machine tools")

        self.assertIsNone(response.errors)
        books = response.data["semanticSearch"]
        self.assertEqual([book["id"] for book in books], [str(self.thermal.id)])

    def test_unpublished_books_are_never_returned(self):
        rows = [
            {
                "book_id": 72,
                "book_name": "Draft Thermal Book",
                "similarity": 0.95,
            }
        ]
        with patch(
            "apps.catalog.services.semantic_search._run_semantic_search",
            return_value=rows,
        ):
            response = run_semantic("thermal")

        self.assertIsNone(response.errors)
        self.assertEqual(response.data["semanticSearch"], [])

    def test_blank_query_is_rejected(self):
        response = run_semantic("   ")
        self.assertEqual(
            response.errors[0].extensions["code"], "BAD_USER_INPUT"
        )

    def test_unavailable_backend_returns_stable_error_code(self):
        with patch(
            "apps.catalog.services.semantic_search._run_semantic_search",
            side_effect=ImportError("sentence-transformers missing"),
        ):
            response = run_semantic("thermal")

        self.assertEqual(
            response.errors[0].extensions["code"], "SEMANTIC_SEARCH_UNAVAILABLE"
        )
