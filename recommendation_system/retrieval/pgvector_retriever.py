#new
from typing import List, Optional, Sequence

from sqlalchemy import text

from ai_features.db.connection import get_engine
from retrieval.retriever import RetrievalHit

# `<=>` is cosine distance; 1 - distance is cosine similarity.
# The greatest/least clamp mirrors semantic_similarity.py.
_BY_BOOK_SQL = """
WITH q AS (
    SELECT embedding_representation_mpnet AS v
    FROM vector_schema.book_embedding_representation
    WHERE book_id = :book_id
)
SELECT r.book_id,
       greatest(
           0.0,
           least(1.0, 1 - (r.embedding_representation_mpnet <=> (SELECT v FROM q)))
       ) AS score
FROM vector_schema.book_embedding_representation r, q
WHERE r.book_id <> :book_id
  AND (
      CAST(:book_ids AS text) IS NULL
      OR r.book_id = ANY(CAST(:book_ids AS integer[]))
  )
ORDER BY r.embedding_representation_mpnet <=> (SELECT v FROM q), r.book_id
LIMIT :k
"""

_BY_EMBEDDING_SQL = """
SELECT r.book_id,
       greatest(
           0.0,
           least(1.0, 1 - (r.embedding_representation_mpnet <=> CAST(:embedding AS vector)))
       ) AS score
FROM vector_schema.book_embedding_representation r
WHERE (
    CAST(:book_ids AS text) IS NULL
    OR r.book_id = ANY(CAST(:book_ids AS integer[]))
)
ORDER BY r.embedding_representation_mpnet <=> CAST(:embedding AS vector), r.book_id
LIMIT :k
"""


def _as_book_id(book_id: str) -> int:
    """The retrieval table keys books by integer id."""
    try:
        return int(book_id)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"book_id {book_id!r} is not an integer; PgVectorRetriever "
            "targets the integer-keyed book_embedding_representation table"
        ) from exc


def _as_pgvector(embedding: Sequence[float]) -> str:
    """pgvector accepts a '[0.1,0.2,...]' literal through CAST."""
    return "[" + ",".join(repr(float(value)) for value in embedding) + "]"


def _as_book_id_array(book_ids: Sequence[str]) -> str:
    """Postgres array literal for `= ANY(CAST(... AS integer[]))`."""
    return "{" + ",".join(str(_as_book_id(book_id)) for book_id in book_ids) + "}"


class PgVectorRetriever:
    """Neighbour search over the pooled mpnet book vectors."""

    def search_by_book(
        self,
        book_id: str,
        k: int,
        *,
        book_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievalHit]:
        if k <= 0:
            return []
        if book_ids is not None and not book_ids:
            return []

        params = {
            "book_id": _as_book_id(book_id),
            "k": k,
            "book_ids": (
                _as_book_id_array(book_ids) if book_ids is not None else None
            ),
        }
        return self._fetch(_BY_BOOK_SQL, params)

    def search_by_embedding(
        self,
        embedding: Sequence[float],
        k: int,
        *,
        book_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievalHit]:
        if k <= 0 or not embedding:
            return []
        if book_ids is not None and not book_ids:
            return []

        params = {
            "embedding": _as_pgvector(embedding),
            "k": k,
            "book_ids": (
                _as_book_id_array(book_ids) if book_ids is not None else None
            ),
        }
        return self._fetch(_BY_EMBEDDING_SQL, params)

    @staticmethod
    def _fetch(sql: str, params: dict) -> List[RetrievalHit]:
        with get_engine().connect() as connection:
            result = connection.execute(text(sql), params)
            return [
                RetrievalHit(book_id=str(row["book_id"]), score=float(row["score"]))
                for row in result.mappings()
            ]