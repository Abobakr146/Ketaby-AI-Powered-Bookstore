"""Book-scoped SQL access.

Reuses semantic_search.database for the shared SQLAlchemy engine and the
password-safe error helper, so the chatbot and semantic search use one
DATABASE_URL and one connection pool.

The existing semantic_search() returns the best chunk per book across the
whole catalog; the chatbot needs the top-k chunks INSIDE one book, so the
queries here are scoped with WHERE book_id = ... .
"""

import logging  # warnings
from typing import Any, Dict, List, Optional, Sequence  # typing

from sqlalchemy import text  # SQL execution
from sqlalchemy.exc import SQLAlchemyError  # DB failures

logger = logging.getLogger(__name__)

# The vector column is interpolated into SQL, so it must come from this
# whitelist and never from user input.
VECTOR_COLUMNS = ("embedding_minilm", "embedding_mpnet")

CHUNKS_TABLE = "vector_schema.book_vectors"  # chunk text + vectors
BOOKS_TABLE = "public.books"  # book metadata
CHAPTERS_TABLE = "public.book_chapter_titles"  # chapter outline


class RetrievalError(Exception):  # DB unreachable / query failed
    """The database could not be reached or a query failed."""


def get_engine():  # shared engine from semantic_search
    """Return the shared SQLAlchemy engine (lazy import).

    Imported inside the function because semantic_search/__init__.py loads
    the embedding model at import time; keeping it lazy means startup does
    not pay that cost.
    """
    try:
        from semantic_search.database import get_engine as shared_engine  # reuse
    except ImportError as exc:  # package missing
        raise RetrievalError("The semantic_search package is required for database access.") from exc
    try:
        return shared_engine()  # creates the engine once
    except Exception as exc:  # missing DATABASE_URL, bad driver, ...
        raise RetrievalError(f"Database connection failed: {exc}") from exc


def vector_literal(embedding: Sequence[float]) -> str:  # pgvector text input
    """Format a Python vector as [0.1,0.2,...] (same as semantic_search)."""
    return "[" + ",".join(f"{value:.6f}" for value in embedding) + "]"


def check_database() -> int:  # CLI --check-db
    """Run SELECT 1 and return 1; raises RetrievalError on failure."""
    try:
        with get_engine().connect() as conn:  # borrow a connection
            return int(conn.execute(text("SELECT 1")).scalar())  # simple probe
    except SQLAlchemyError as exc:  # connection/query failure
        raise RetrievalError(f"Database check failed: {exc}") from exc


def fetch_book_row(book_id: str) -> Optional[Dict[str, Any]]:  # metadata row
    """Return the public.books row as a dict, or None if the book is absent."""
    sql = text(f"SELECT * FROM {BOOKS_TABLE} WHERE book_id = CAST(:book_id AS INTEGER)")
    try:
        with get_engine().connect() as conn:  # read-only connection
            row = conn.execute(sql, {"book_id": book_id}).mappings().first()  # one row
            return dict(row) if row is not None else None  # dict is easier to .get()
    except SQLAlchemyError as exc:  # bad id / DB down
        raise RetrievalError(f"Failed to load book {book_id}: {exc}") from exc


def fetch_authors(book_id: str) -> List[str]:  # author names
    sql = text("""
        SELECT a.author
        FROM public.books_authors ba
        JOIN public.authors a ON a.author_id = ba.author_id
        WHERE ba.book_id = CAST(:book_id AS INTEGER)
        ORDER BY a.author
    """)
    return _fetch_strings(sql, book_id)  # shared runner


def fetch_topics(book_id: str) -> List[str]:  # topic names
    sql = text("""
        SELECT t.topic
        FROM public.books_topics bt
        JOIN public.topics t ON t.topic_id = bt.topic_id
        WHERE bt.book_id = CAST(:book_id AS INTEGER)
        ORDER BY t.topic
    """)
    return _fetch_strings(sql, book_id)  # shared runner


def fetch_related_subjects(book_id: str) -> List[str]:  # subject names
    sql = text("""
        SELECT rs.related_subject
        FROM public.books_related_subjects brs
        JOIN public.related_subjects rs ON rs.related_subject_id = brs.related_subject_id
        WHERE brs.book_id = CAST(:book_id AS INTEGER)
        ORDER BY rs.related_subject
    """)
    return _fetch_strings(sql, book_id)  # shared runner


def fetch_chapters(book_id: str) -> List[Dict[str, Any]]:  # chapter outline
    sql = text(f"""
        SELECT chapter_title, chapter_level, chapter_page_number
        FROM {CHAPTERS_TABLE}
        WHERE book_id = CAST(:book_id AS INTEGER)
        ORDER BY chapter_page_number NULLS LAST, chapter_title
    """)
    try:
        with get_engine().connect() as conn:  # read-only
            rows = conn.execute(sql, {"book_id": book_id}).mappings().all()  # all chapters
            return [dict(row) for row in rows]  # plain dicts
    except SQLAlchemyError as exc:  # DB failure
        raise RetrievalError(f"Failed to load chapters for book {book_id}: {exc}") from exc


def search_chunks(  # vector search inside ONE book
    book_id: str,  # scope
    query_embedding: Sequence[float],  # question vector
    vector_column: str,  # embedding_minilm / embedding_mpnet
    limit: int,  # candidate pool size
) -> List[Dict[str, Any]]:  # rows with similarity
    if vector_column not in VECTOR_COLUMNS:  # never interpolate untrusted text
        raise ValueError(f"Unsupported vector column {vector_column!r}")

    # The column is whitelisted above; the rest is parameterized.
    sql = text(f"""
        SELECT
            bv.vector_id::text AS vector_id,
            bv.chunk_title,
            bv.chunk_text,
            1 - (bv.{vector_column} <=> CAST(:query_vector AS vector)) AS similarity
        FROM {CHUNKS_TABLE} bv
        WHERE bv.book_id = CAST(:book_id AS INTEGER)
        ORDER BY bv.{vector_column} <=> CAST(:query_vector AS vector)
        LIMIT :limit
    """)
    try:
        with get_engine().connect() as conn:  # read-only
            rows = conn.execute(
                sql,
                {
                    "book_id": book_id,
                    "query_vector": vector_literal(query_embedding),
                    "limit": limit,
                },
            ).mappings().all()
            return [dict(row) for row in rows]  # similarity included
    except SQLAlchemyError as exc:  # DB failure
        raise RetrievalError(f"Vector search failed for book {book_id}: {exc}") from exc


def fetch_chunks(book_id: str, limit: int) -> List[Dict[str, Any]]:  # keyword fallback
    """Return chunk text without vectors, used when the model is unavailable."""
    sql = text(f"""
        SELECT bv.vector_id::text AS vector_id, bv.chunk_title, bv.chunk_text
        FROM {CHUNKS_TABLE} bv
        WHERE bv.book_id = CAST(:book_id AS INTEGER)
        ORDER BY bv.vector_id
        LIMIT :limit
    """)
    try:
        with get_engine().connect() as conn:  # read-only
            rows = conn.execute(sql, {"book_id": book_id, "limit": limit}).mappings().all()
            return [dict(row) for row in rows]  # no similarity column
    except SQLAlchemyError as exc:  # DB failure
        raise RetrievalError(f"Failed to load chunks for book {book_id}: {exc}") from exc


def _fetch_strings(sql, book_id: str) -> List[str]:  # shared single-column runner
    try:
        with get_engine().connect() as conn:  # read-only
            rows = conn.execute(sql, {"book_id": book_id}).all()  # one column
            return [str(row[0]) for row in rows if row[0]]  # drop nulls
    except SQLAlchemyError as exc:  # DB failure
        raise RetrievalError(f"Failed to load related data for book {book_id}: {exc}") from exc