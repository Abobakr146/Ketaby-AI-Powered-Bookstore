"""Homepage catalog retrieval over features.mv_books only.

One row per book: metadata plus the description embedding representation.
No chunks, no semantic_search, no joins: the MV already aggregates authors and
topics and stores both representation columns in the same row.
"""

import ast  # legacy "['A', 'B']" string shapes
import json  # modern text[] exports
import logging  # warnings
from typing import Any, Dict, List, Optional  # typing

from ai_features.book_assistant_chatbot.retrieval import database  # SQL helpers
from ai_features.book_assistant_chatbot.retrieval.embeddings import (  # query vectors
    EmbeddingError,
    get_embedder,
)
from ai_features.book_assistant_chatbot.retrieval.retrieval_config import RetrievalConfig  # tuning
from ai_features.book_assistant_chatbot.retrieval.retriever import BookNotFound  # shared error type
from ai_features.book_assistant_chatbot.schemas import BookCard, BookQuery  # models
from ai_features.translation import translate_to_english  # Arabic query -> English

logger = logging.getLogger(__name__)  # module logger


class BookCatalogRetriever:  # one instance per process
    """Run a BookQuery against features.mv_books."""

    def __init__(self, config: Optional[RetrievalConfig] = None) -> None:  # DI-friendly
        self.config = config or RetrievalConfig.from_env()  # tuning from env
        self._embedder = None  # lazy SentenceTransformer
        self._embedder_failed = False  # sticky: never retry a broken model

    @property
    def capabilities(self) -> str:  # what the planner may ask for today
        return database.catalog_capabilities()  # cached, DB-backed

    def search(self, plan: BookQuery) -> List[BookCard]:  # execute one structured plan
        semantic = translate_to_english(plan.semantic_query or "").strip()  # translate Arabic before embedding
        embedding = self._embed(semantic) if semantic else None  # query vector or None
        if semantic and embedding is None:  # model unavailable: keep filters working
            logger.warning("Description embeddings unavailable; using metadata filters only.")
        rows = database.search_books(  # single SQL statement
            plan,
            embedding,
            self.config.vector_column,  # embedding_minilm by default
            self.config.store_min_similarity,  # cosine floor
        )
        return [self._to_card(row) for row in rows if row.get("book_id")]  # skip malformed rows

    def card_for_book(self, book_id: str) -> BookCard:  # target_book_id from the plan
        row = database.fetch_catalog_row(book_id)  # same source as search()
        if row is None:  # the model hallucinated an id
            raise BookNotFound(f"Unknown book {book_id!r}")
        return self._to_card(row)  # one card, similarity 0.0

    def _to_card(self, row: Dict[str, Any]) -> BookCard:  # DB row -> frontend card
        return BookCard(
            book_id=str(row.get("book_id") or ""),  # MV id as text
            title=str(row.get("title") or ""),  # MV title
            authors=_names(row.get("authors")),  # text[] or legacy string
            topics=_names(row.get("topics")),  # text[] or legacy string
            average_rating=_to_float(row.get("avg_rating")),  # MV rating
            num_ratings=_to_int(row.get("num_ratings")),  # optional column
            cover_url=str(row.get("cover_url") or ""),  # optional column
            description=str(row.get("description") or "").replace("\xa0", " "),  # prompt text
            similarity=_to_float(row.get("similarity")) or 0.0,  # 0 when no query
            price=_to_float(row.get("price")),  # optional column
            num_pages=_to_int(row.get("num_pages")),  # optional column
            is_available=_to_bool(row.get("is_available")),  # None = unknown
        )

    def _embed(self, text_value: str) -> Optional[List[float]]:  # lazy, failure-tolerant
        if self._embedder_failed:  # do not pay the load cost twice
            return None
        if self._embedder is None:  # first call
            try:
                self._embedder = get_embedder(self.config.embedding_model)  # cached model
            except EmbeddingError as exc:  # package/model missing
                logger.warning("Query embeddings unavailable (%s); filters only.", exc)
                self._embedder_failed = True  # remember the failure
                return None
        try:
            return self._embedder.embed(text_value)  # one vector
        except Exception as exc:  # runtime failure
            logger.warning("Query embedding failed (%s); filters only.", exc)
            self._embedder_failed = True  # remember the failure
            return None


def _names(value: Any) -> List[str]:  # MV text[] / JSON list / legacy python list string
    if value is None:  # no value
        return []
    if isinstance(value, str):  # legacy export shape
        parsed = _parse_list(value)  # try JSON then python literal
        if parsed is None:  # a single name, not a list
            stripped = value.strip()  # trim
            return [stripped] if stripped else []
        value = parsed  # continue with the list
    if isinstance(value, (list, tuple)):  # real array
        return [str(item) for item in value if str(item).strip()]  # drop blanks
    return [str(value)]  # unexpected scalar


def _parse_list(value: str) -> Optional[List[Any]]:  # JSON first, python literal second
    try:
        parsed = json.loads(value)  # modern shape
    except json.JSONDecodeError:
        parsed = None  # fall through
    if isinstance(parsed, list):
        return parsed  # done
    try:
        parsed = ast.literal_eval(value)  # legacy "['A', 'B']"
    except (ValueError, SyntaxError):
        return None  # not a list at all
    return list(parsed) if isinstance(parsed, (list, tuple)) else None  # list or None


def _to_float(value: Any) -> Optional[float]:  # Decimal/None -> float
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> Optional[int]:  # Decimal/None -> int
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_bool(value: Any) -> Optional[bool]:  # None stays None (the MV cannot tell)
    if value is None:
        return None
    return bool(value)
