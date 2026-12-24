# #new
# from typing import List, Optional, Sequence

# from sqlalchemy import text

# from ai_features.db.connection import get_engine
# from retrieval.retriever import RetrievalHit

# # `<=>` is cosine distance; 1 - distance is cosine similarity.
# # The greatest/least clamp mirrors semantic_similarity.py.
# _BY_BOOK_SQL = """
# WITH q AS (
#     SELECT embedding_representation_minilm AS v
#     FROM vector_schema.book_embedding_representation
#     WHERE book_id = :book_id
# )
# SELECT r.book_id,
#        greatest(
#            0.0,
#            least(1.0, 1 - (r.embedding_representation_minilm <=> (SELECT v FROM q)))
#        ) AS score
# FROM vector_schema.book_embedding_representation r, q
# WHERE r.book_id <> :book_id
#   AND (
#       CAST(:book_ids AS text) IS NULL
#       OR r.book_id = ANY(CAST(:book_ids AS integer[]))
#   )
# ORDER BY r.embedding_representation_minilm <=> (SELECT v FROM q), r.book_id
# LIMIT :k
# """

# _BY_EMBEDDING_SQL = """
# SELECT r.book_id,
#        greatest(
#            0.0,
#            least(1.0, 1 - (r.embedding_representation_minilm <=> CAST(:embedding AS vector)))
#        ) AS score
# FROM vector_schema.book_embedding_representation r
# WHERE (
#     CAST(:book_ids AS text) IS NULL
#     OR r.book_id = ANY(CAST(:book_ids AS integer[]))
# )
# ORDER BY r.embedding_representation_minilm <=> CAST(:embedding AS vector), r.book_id
# LIMIT :k
# """


# def _as_book_id(book_id: str) -> int:
#     """The retrieval table keys books by integer id."""
#     try:
#         return int(book_id)
#     except (TypeError, ValueError) as exc:
#         raise ValueError(
#             f"book_id {book_id!r} is not an integer; PgVectorRetriever "
#             "targets the integer-keyed book_embedding_representation table"
#         ) from exc


# def _as_pgvector(embedding: Sequence[float]) -> str:
#     """pgvector accepts a '[0.1,0.2,...]' literal through CAST."""
#     return "[" + ",".join(repr(float(value)) for value in embedding) + "]"


# def _as_book_id_array(book_ids: Sequence[str]) -> str:
#     """Postgres array literal for `= ANY(CAST(... AS integer[]))`."""
#     return "{" + ",".join(str(_as_book_id(book_id)) for book_id in book_ids) + "}"


# class PgVectorRetriever:
#     """Neighbour search over the pooled minilm book vectors."""

#     def search_by_book(
#         self,
#         book_id: str,
#         k: int,
#         *,
#         book_ids: Optional[Sequence[str]] = None,
#     ) -> List[RetrievalHit]:
#         if k <= 0:
#             return []
#         if book_ids is not None and not book_ids:
#             return []

#         params = {
#             "book_id": _as_book_id(book_id),
#             "k": k,
#             "book_ids": (
#                 _as_book_id_array(book_ids) if book_ids is not None else None
#             ),
#         }
#         return self._fetch(_BY_BOOK_SQL, params)

#     def search_by_embedding(
#         self,
#         embedding: Sequence[float],
#         k: int,
#         *,
#         book_ids: Optional[Sequence[str]] = None,
#     ) -> List[RetrievalHit]:
#         if k <= 0 or not embedding:
#             return []
#         if book_ids is not None and not book_ids:
#             return []

#         params = {
#             "embedding": _as_pgvector(embedding),
#             "k": k,
#             "book_ids": (
#                 _as_book_id_array(book_ids) if book_ids is not None else None
#             ),
#         }
#         return self._fetch(_BY_EMBEDDING_SQL, params)

#     @staticmethod
#     def _fetch(sql: str, params: dict) -> List[RetrievalHit]:
#         with get_engine().connect() as connection:
#             result = connection.execute(text(sql), params)
#             return [
#                 RetrievalHit(book_id=str(row["book_id"]), score=float(row["score"]))
#                 for row in result.mappings()
#             ]








# Read-only neighbour search over features.mv_books (MiniLM representations).
from typing import List, Optional, Sequence

from sqlalchemy import text

from ai_features.db.connection import get_engine
from ai_features.db.loaders import BOOK_EMBEDDING_COLUMNS, BOOKS_VIEW
from .retriever import RetrievalHit

# Column name comes from the single owner of MV names (loaders.BOOK_EMBEDDING_COLUMNS).
_VECTOR = BOOK_EMBEDDING_COLUMNS["minilm"]  # embedding_representation_minilm

# `<=>` is cosine distance; 1 - distance is cosine similarity.
# The greatest/least clamp mirrors semantic_similarity.py.
# The implicit join with `q` returns zero rows when the source book has no
# representation (q is empty), so a missing vector never scores 1.0.
_BY_BOOK_SQL = f"""
WITH q AS (
    SELECT CAST({_VECTOR} AS vector) AS v
    FROM {BOOKS_VIEW}
    WHERE book_id::text = CAST(:book_id AS text)
      AND {_VECTOR} IS NOT NULL
)
SELECT r.book_id::text AS book_id,
       greatest(
           0.0,
           least(1.0, 1 - (CAST(r.{_VECTOR} AS vector) <=> (SELECT v FROM q)))
       ) AS score
FROM {BOOKS_VIEW} r, q
WHERE r.book_id::text <> CAST(:book_id AS text)
  AND r.{_VECTOR} IS NOT NULL
  AND (
      CAST(:book_ids AS text) IS NULL
      OR r.book_id::text = ANY(CAST(:book_ids AS text[]))
  )
ORDER BY CAST(r.{_VECTOR} AS vector) <=> (SELECT v FROM q), r.book_id
LIMIT :k
"""

_BY_EMBEDDING_SQL = f"""
SELECT r.book_id::text AS book_id,
       greatest(
           0.0,
           least(1.0, 1 - (CAST(r.{_VECTOR} AS vector) <=> CAST(:embedding AS vector)))
       ) AS score
FROM {BOOKS_VIEW} r
WHERE r.{_VECTOR} IS NOT NULL
  AND (
      CAST(:book_ids AS text) IS NULL
      OR r.book_id::text = ANY(CAST(:book_ids AS text[]))
  )
ORDER BY CAST(r.{_VECTOR} AS vector) <=> CAST(:embedding AS vector), r.book_id
LIMIT :k
"""


def _as_book_id(book_id: str) -> int:
    """Book ids are integers in features.mv_books."""
    try:
        return int(book_id)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"book_id {book_id!r} is not an integer") from exc


def _as_pgvector(embedding: Sequence[float]) -> str:
    """pgvector accepts a '[0.1,0.2,...]' literal through CAST."""
    return "[" + ",".join(repr(float(value)) for value in embedding) + "]"


def _as_book_id_array(book_ids: Sequence[str]) -> str:
    """Postgres text[] literal for `= ANY(CAST(... AS text[]))`."""
    return "{" + ",".join(str(_as_book_id(book_id)) for book_id in book_ids) + "}"


class PgVectorRetriever:
    """Neighbour search over the pooled MiniLM book vectors in features.mv_books."""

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
            "book_id": str(_as_book_id(book_id)),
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