"""Read-only retrieval adapters for the homepage chatbot.

Catalog search remains owned by BookCatalogRetriever. Similar-book search uses
the recommendation system's pgvector neighbour retriever over
features.mv_books.embedding_representation_minilm. Personalized
recommendations are delegated to the existing RecommendationService.

All public methods return BookCard objects so the homepage generation layer
does not need separate response formatting for each route.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from ai_features.book_assistant_chatbot.retrieval.catalog import BookCatalogRetriever
from ai_features.book_assistant_chatbot.schemas import BookCard, BookQuery


class HomepageRetriever:
    """Facade over catalog, similar-book, and personalized retrieval."""

    def __init__(
        self,
        *,
        catalog: Optional[BookCatalogRetriever] = None,
        similar_retriever: Optional[Any] = None,
    ) -> None:
        self.catalog = catalog or BookCatalogRetriever()
        self._similar_retriever = similar_retriever

    @property
    def capabilities(self) -> str:
        """Return the current catalog capabilities for the query planner."""
        return self.catalog.capabilities

    def catalog_search(self, plan: BookQuery) -> List[BookCard]:
        """Search the bookstore catalog using the existing structured plan."""
        return self.catalog.search(plan)

    def book_lookup(self, title: str, *, limit: int = 5) -> List[BookCard]:
        """Find catalog cards whose titles match a requested book title."""
        requested = " ".join(str(title or "").casefold().split())
        if not requested:
            return []

        candidates = self.catalog.search(
            BookQuery(
                semantic_query=str(title).strip(),
                limit=max(1, min(int(limit) * 3, 20)),
            )
        )
        exact: List[BookCard] = []
        partial: List[BookCard] = []
        for card in candidates:
            candidate_title = " ".join(card.title.casefold().split())
            if candidate_title == requested:
                exact.append(card)
            elif requested in candidate_title or candidate_title in requested:
                partial.append(card)
        return (exact + partial)[: max(1, min(int(limit), 20))]

    def similar_books(
        self,
        book_id: str,
        *,
        limit: int = 5,
        candidate_book_ids: Optional[Sequence[str]] = None,
    ) -> List[BookCard]:
        """Return nearest books using the pooled book representation."""
        if limit <= 0:
            return []
        retriever = self._get_similar_retriever()
        hits = retriever.search_by_book(
            str(book_id),
            int(limit),
            book_ids=candidate_book_ids,
        )

        cards: List[BookCard] = []
        for hit in hits:
            try:
                card = self.catalog.card_for_book(str(hit.book_id))
            except Exception:
                # A stale vector row should not break the homepage response.
                continue
            cards.append(
                card.model_copy(update={"similarity": float(hit.score)})
            )
        return cards

    def personalized_books(
        self,
        recommendation_service: Any,
        *,
        user: Any,
        user_interactions: list,
        interacted_books: Dict[str, Any],
        catalog_books: List[Any],
        user_book_states: Dict[str, Any],
        limit: Optional[int] = None,
        rng: Any = None,
        catalog_version: Optional[str] = None,
    ) -> List[BookCard]:
        """Delegate personalization to recommendation_system.RecommendationService."""
        result = recommendation_service.get_recommendations(
            user=user,
            user_interactions=user_interactions,
            interacted_books=interacted_books,
            catalog_books=catalog_books,
            user_book_states=user_book_states,
            limit=limit,
            rng=rng,
            catalog_version=catalog_version,
        )

        cards: List[BookCard] = []
        for item in result.items:
            try:
                card = self.catalog.card_for_book(str(item.book_id))
            except Exception:
                continue
            cards.append(card)
        return cards

    def _get_similar_retriever(self) -> Any:
        if self._similar_retriever is None:
            from recommendation_system.retrieval.pgvector_retriever import (
                PgVectorRetriever,
            )

            self._similar_retriever = PgVectorRetriever()
        return self._similar_retriever
