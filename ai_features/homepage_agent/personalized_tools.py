"""Backend-injected personalization tools for the homepage agent.

The LLM supplies only a book reference or result limit. User identity and
reader data are supplied by the backend service that constructs this adapter.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ai_features.db.loaders import (
    load_books_from_db,
    load_reader_data,
)
from ai_features.personalized_preview.context_builder import build_reader_context
from ai_features.personalized_preview.schemas import PreviewRequest


class HomepagePersonalization:
    """Connect one authenticated reader to recommendation-related tools."""

    def __init__(
        self,
        *,
        user_id: str,
        recommendation_service: Any,
        preview_service: Any,
        why_recommended_service: Optional[Any] = None,
        books: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.user_id = str(user_id)
        self.recommendation_service = recommendation_service
        self.preview_service = preview_service
        self.why_recommended_service = why_recommended_service
        self._books = books

    def recommend(self, *, limit: int = 5) -> Dict[str, Any]:
        """Run the existing RecommendationService for the injected reader."""
        result, books = self._recommendation_result(limit=limit)
        return {
            "books": [
                {
                    **books[item.book_id].model_dump(),
                    "recommendation_score": item.score,
                    "recommendation_source": item.source,
                    "recommendation_reasons": [
                        reason.model_dump()
                        if hasattr(reason, "model_dump")
                        else str(reason)
                        for reason in item.reasons
                    ],
                }
                for item in result.items
                if item.book_id in books
            ],
            "user_state": str(result.user_state),
            "algorithm_version": result.algorithm_version,
        }

    def profile_preferences(self) -> Dict[str, Any]:
        """Return the user's stored reading preferences."""
        user, states, interactions = load_reader_data(self.user_id)
        return {
            "preferred_topics": list(getattr(user, "preferred_topics", []) or []),
            "favorite_authors": list(getattr(user, "favorite_authors", []) or []),
            "goals": list(getattr(user, "goals", []) or []),
            "reading_activity": {
                "tracked_books": len(states),
                "recorded_interactions": len(interactions),
            },
        }

    def why_recommended(self, *, book_id: str, language: Optional[str] = None) -> Dict[str, Any]:
        """Explain why a book was recommended to the injected reader."""
        if self.why_recommended_service is None:
            return {
                "book_id": str(book_id),
                "error": "Why Recommended service is not configured.",
            }

        result, books = self._recommendation_result(limit=20)
        item = next(
            (candidate for candidate in result.items
             if str(candidate.book_id) == str(book_id)),
            None,
        )
        if item is None:
            return {
                "book_id": str(book_id),
                "error": "This book was not found in the user's recommendations.",
            }

        explanation = self.why_recommended_service.explain(
            self.user_id,
            str(book_id),
            item.reasons,
            language=language,
        )
        return {
            "book_id": str(book_id),
            "book_title": books[str(book_id)].title,
            "explanation": explanation,
            "recommendation_source": str(item.source),
            "recommendation_reasons": [
                reason.model_dump()
                if hasattr(reason, "model_dump")
                else str(reason)
                for reason in item.reasons
            ],
        }

    def _recommendation_result(self, *, limit: int) -> Any:
        """Load reader data and run the existing recommendation service."""
        user, states, interactions = load_reader_data(self.user_id)
        books = self._catalog()
        interacted_books = {
            interaction.book_id: books[interaction.book_id]
            for interaction in interactions
            if interaction.book_id in books
        }
        result = self.recommendation_service.get_recommendations(
            user=user,
            user_interactions=interactions,
            interacted_books=interacted_books,
            catalog_books=list(books.values()),
            user_book_states={
                state.book_id: state
                for state in states
            },
            limit=max(1, min(int(limit), 20)),
        )
        return result, books

    def preview(self, *, book_id: str, language: Optional[str] = None) -> Dict[str, Any]:
        """Generate a personalized preview for one catalog book."""
        user, states, interactions = load_reader_data(self.user_id)
        books = self._catalog()
        target = books.get(str(book_id))
        if target is None:
            return {
                "preview": "",
                "error": f"Unknown book_id {book_id!r}",
            }

        reader_context = build_reader_context(
            user,
            states,
            interactions,
            books,
            exclude_book_id=str(book_id),
        )
        request = PreviewRequest(
            language=language,
            book_title=target.title,
            book_description=target.description,
            book_topics=list(target.topics),
            book_related_subjects=list(target.related_subjects),
            book_chapters_level2=list(target.chapters_level_2),
            reader_context=reader_context,
        )
        preview = self.preview_service.generate_preview(
            request,
            user_id=self.user_id,
            book_id=str(book_id),
        )
        return {
            "book_id": str(book_id),
            "book_title": target.title,
            "preview": preview,
        }

    def _catalog(self) -> Dict[str, Any]:
        if self._books is None:
            self._books = load_books_from_db()
        return self._books
