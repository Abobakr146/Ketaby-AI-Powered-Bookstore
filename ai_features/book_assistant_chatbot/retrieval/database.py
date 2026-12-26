"""Book-scoped SQL access.

Book metadata comes from features.mv_books; passages come from
vector_schema.book_vectors (the only store without an MV equivalent).
Both use the shared read-only engine in ai_features.db.connection.
"""

import logging  # warnings
from typing import Any, Dict, List, Optional, Sequence  # typing

from sqlalchemy import text  # SQL execution
from sqlalchemy.exc import SQLAlchemyError  # DB failures
from functools import lru_cache  # cache the MV column list

from ai_features.book_assistant_chatbot.schemas import BookQuery  # structured catalog plan

logger = logging.getLogger(__name__)

# The vector column is interpolated into SQL, so it must come from this
# whitelist and never from user input.
VECTOR_COLUMNS = ("embedding_minilm",)


class RetrievalError(Exception):  # DB unreachable / query failed
    """The database could not be reached or a query failed."""


def get_engine():  # ONE engine shared with every other AI feature
    """Return the shared read-only SQLAlchemy engine (lazy import).

    ai_features.db.connection owns the single engine for the features schema.
    Importing it here keeps startup cheap and avoids importing
    semantic_search/__init__.py, which loads SentenceTransformer eagerly.
    """
    try:
        from ai_features.db.connection import get_engine as shared_engine  # shared pool
    except ImportError as exc:  # package missing
        raise RetrievalError(
            "ai_features.db.connection is required for database access."
        ) from exc
    try:
        return shared_engine()  # cached per process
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


CHUNKS_TABLE = "vector_schema.book_vectors"  # chunks only (no MV equivalent)
CATALOG_VIEW = "features.mv_books"  # ONE book-metadata source

def fetch_book_row(book_id: str) -> Optional[Dict[str, Any]]:  # metadata from the MV
    """Return the features.mv_books row as a dict, or None if the book is absent."""
    sql = text(f"SELECT * FROM {CATALOG_VIEW} WHERE book_id::text = :book_id")
    try:
        with get_engine().connect() as conn:  # read-only connection
            row = conn.execute(sql, {"book_id": str(book_id)}).mappings().first()
            return dict(row) if row is not None else None
    except SQLAlchemyError as exc:
        raise RetrievalError(f"Failed to load book {book_id}: {exc}") from exc


RAW_CHAPTERS_TABLE = '"raw_data"."book_chapter_titles"'


def fetch_chapters(book_id: str) -> List[Dict[str, Any]]:
    """
    Read chapter titles, hierarchy levels and page numbers
    from raw_data.book_chapter_titles.

    Read-only query.
    """
    sql = text(f"""
        SELECT
            "chapter_title_id"::text AS chapter_title_id,
            "book_id"::text AS book_id,
            "chapter_title" AS chapter_title,
            "chapter_level" AS chapter_level,
            "chapter_page_number" AS page_number
        FROM {RAW_CHAPTERS_TABLE}
        WHERE "book_id"::text = :book_id
        ORDER BY
            "chapter_page_number" NULLS LAST,
            "chapter_level",
            "chapter_title_id"
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(
                sql,
                {"book_id": str(book_id)},
            ).mappings().all()

            return [dict(row) for row in rows]

    except SQLAlchemyError as exc:
        raise RetrievalError(
            f"Failed to load chapters for book {book_id}: {exc}"
        ) from exc
    

def search_chunks(  # vector search inside ONE book
    book_id: str,  # scope
    query_embedding: Sequence[float],  # question vector
    vector_column: str,  # embedding_minilm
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


def fetch_chunks(  # keyword fallback
    book_id: str,
    limit: int,
) -> List[Dict[str, Any]]:
    """Return chunk text without vectors, used when the model is unavailable."""
    sql = text(f"""
        SELECT
            bv.vector_id::text AS vector_id,
            bv.chunk_title,
            bv.chunk_text
        FROM {CHUNKS_TABLE} bv
        WHERE bv.book_id = CAST(:book_id AS INTEGER)
        ORDER BY bv.vector_id
        LIMIT :limit
    """)
    try:
        with get_engine().connect() as conn:  # read-only
            rows = conn.execute(
                sql,
                {"book_id": book_id, "limit": limit},
            ).mappings().all()
            return [dict(row) for row in rows]  # no similarity column
    except SQLAlchemyError as exc:  # DB failure
        raise RetrievalError(f"Failed to load chunks for book {book_id}: {exc}") from exc


def fetch_chunks_by_ids(
    book_id: str,
    chunk_ids: Sequence[str],
) -> List[Dict[str, Any]]:
    """Read specific existing chunks for a local chatbot-side mapping."""
    normalized = [str(chunk_id).strip() for chunk_id in chunk_ids if str(chunk_id).strip()]
    if not normalized:
        return []

    placeholders = ", ".join(
        f":chunk_id_{position}" for position in range(len(normalized))
    )
    sql = text(f"""
        SELECT
            bv.vector_id::text AS vector_id,
            bv.chunk_title,
            bv.chunk_text
        FROM {CHUNKS_TABLE} bv
        WHERE bv.book_id = CAST(:book_id AS INTEGER)
          AND bv.vector_id::text IN ({placeholders})
        ORDER BY bv.vector_id
    """)
    params: Dict[str, Any] = {"book_id": book_id}
    params.update(
        {
            f"chunk_id_{position}": chunk_id
            for position, chunk_id in enumerate(normalized)
        }
    )
    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql, params).mappings().all()
            return [dict(row) for row in rows]
    except SQLAlchemyError as exc:
        raise RetrievalError(
            f"Failed to load selected chunks for book {book_id}: {exc}"
        ) from exc


MV_VECTOR_COLUMNS = {  # config.vector_column -> features.mv_books column
    "embedding_minilm": "embedding_representation_minilm",  # 384-d MiniLM representation
}    

CATALOG_REQUIRED_COLUMNS = (  # columns the homepage cannot work without
    "book_id",
    "title",
    "description",
    "avg_rating",
    "authors",
    "topics",
)

CATALOG_OPTIONAL_COLUMNS = {  # column -> SQL value used when the MV does not have it yet
    "price": "NULL::numeric",
    "num_pages": "NULL::integer",
    "num_ratings": "NULL::integer",
    "is_available": "NULL::boolean",
    "cover_url": "NULL::text",
}

CATALOG_FIELD_LABELS = {  # column -> wording used in the "not available yet" answer
    "price": "price",
    "num_pages": "page count",
    "num_ratings": "number of ratings",
    "is_available": "availability",
}

# Public catalog field -> physical column in features.mv_books.
# The application schema uses num_pages, while the materialized view exposes
# the same value as number_of_pages.
CATALOG_SOURCE_COLUMNS = {
    "num_pages": "number_of_pages",
}


class CatalogFieldUnavailable(RetrievalError):  # the plan needs a column the MV lacks
    """The plan asked for catalog data that features.mv_books does not expose yet."""

    def __init__(self, fields: Sequence[str]) -> None:  # fields = column names
        self.fields = sorted(set(fields))  # stable order for logs and tests
        labels = [CATALOG_FIELD_LABELS.get(field, field) for field in self.fields]  # readable
        self.user_message = (  # honest answer instead of silently dropping the filter
            "The bookstore catalog does not provide " + ", ".join(labels) + " yet, "
            "so I cannot answer that. Ask me about topics, ratings, authors, or descriptions."
        )
        super().__init__(self.user_message)  # RetrievalError message


@lru_cache(maxsize=1)  # one metadata query per process
def catalog_columns() -> frozenset:  # column names that actually exist in the MV
    """Read information_schema once so missing columns degrade instead of crashing."""
    sql = text("""
        SELECT a.attname AS column_name
        FROM pg_attribute AS a
        JOIN pg_class AS c ON c.oid = a.attrelid
        JOIN pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'features'
          AND c.relname = 'mv_books'
          AND c.relkind IN ('m', 'v', 'r')
          AND a.attnum > 0
          AND NOT a.attisdropped
        ORDER BY a.attnum
    """)
    try:
        with get_engine().connect() as conn:  # read-only connection
            names = frozenset(str(row[0]) for row in conn.execute(sql).all())  # plain set
    except SQLAlchemyError as exc:  # DB down / no permission
        raise RetrievalError(f"Could not inspect features.mv_books: {exc}") from exc
    if not names:  # view missing or not visible from this DATABASE_URL
        raise RetrievalError(
            "features.mv_books is not visible. Run the OLAP ETL or check DATABASE_URL."
        )
    missing = [column for column in CATALOG_REQUIRED_COLUMNS if column not in names]  # must exist
    if missing:  # the view shape changed under us
        raise RetrievalError(f"features.mv_books is missing required columns: {missing}")
    return names  # cached for the process lifetime


def catalog_capabilities() -> str:  # one line for the planner prompt
    """Describe what the homepage planner may ask for right now."""
    try:
        columns = catalog_columns()  # cached metadata
    except RetrievalError:  # never block the LLM call on a metadata failure
        return "unknown (the catalog metadata could not be read)"
    available = ["description similarity", "rating filter", "sort by rating"]  # always there
    if "price" in columns:  # added by the data team
        available += ["price filter", "sort by price"]
    if _has_catalog_column(columns, "num_pages"):  # added by the data team
        available += ["page-count filter", "sort by page count"]
    if "num_ratings" in columns:  # added by the data team
        available += ["sort by number of ratings"]
    if _has_catalog_column(columns, "is_available"):  # added by the data team
        available += ["availability filter"]
    line = "available: " + ", ".join(available)  # what the planner may use
    missing = [
    CATALOG_FIELD_LABELS.get(c, c)  # fall back to the raw column name
    for c in CATALOG_OPTIONAL_COLUMNS
    if not _has_catalog_column(columns, c)
    ]
    if missing:  # what it must not use
        line += ". not available yet: " + ", ".join(missing)
    return line


def search_books(  # homepage catalog search over features.mv_books
    plan: "BookQuery",  # structured plan extracted by the LLM
    query_embedding: Optional[Sequence[float]],  # question vector, or None for filters only
    vector_column: str,  # embedding_minilm
    min_similarity: float,  # cosine floor for the representation match
) -> List[Dict[str, Any]]:  # one row per book; similarity may be NULL
    columns = catalog_columns()  # cached MV shape
    if vector_column not in MV_VECTOR_COLUMNS:  # never interpolate untrusted text
        raise ValueError(f"Unsupported vector column {vector_column!r}")
    unsupported = _unsupported_plan_fields(plan, columns)  # filters the MV cannot answer
    if unsupported:  # fail honestly instead of returning wrong books
        raise CatalogFieldUnavailable(unsupported)

    vector_name = MV_VECTOR_COLUMNS[vector_column]  # whitelisted column name
    clauses: List[str] = []  # WHERE fragments, all parameterized
    params: Dict[str, Any] = {"limit": max(1, min(int(plan.limit or 5), 20))}  # card count

    if plan.min_rating is not None:  # rating floor
        clauses.append("b.avg_rating >= :min_rating")
        params["min_rating"] = float(plan.min_rating)
    if plan.min_price is not None:  # price floor (column guaranteed present here)
        clauses.append("b.price >= :min_price")
        params["min_price"] = float(plan.min_price)
    if plan.max_price is not None:  # price ceiling
        clauses.append("b.price <= :max_price")
        params["max_price"] = float(plan.max_price)
    page_column = _catalog_source_column("num_pages")
    if plan.min_pages is not None:  # pages floor
        clauses.append(f"b.{page_column} >= :min_pages")
        params["min_pages"] = int(plan.min_pages)
    if plan.max_pages is not None:  # pages ceiling
        clauses.append(f"b.{page_column} <= :max_pages")
        params["max_pages"] = int(plan.max_pages)
    if plan.available_only:  # in stock only
        clauses.append("b.is_available = TRUE")

    if query_embedding is not None:  # semantic constraint on the description representation
        params["query_vector"] = vector_literal(query_embedding)  # pgvector text input
        params["min_similarity"] = float(min_similarity)  # threshold from config
        # CAST works whether the MV stores the column as vector or as text.
        distance = f"(CAST(b.{vector_name} AS vector) <=> CAST(:query_vector AS vector))"
        clauses.append(f"(b.{vector_name} IS NOT NULL AND 1 - {distance} >= :min_similarity)")
        similarity = f"1 - {distance} AS similarity"  # score for the card
        relevance = distance  # smaller distance = closer
    else:  # structured filters only
        similarity = "NULL::double precision AS similarity"
        relevance = None

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""  # optional filters
    order_sql = _catalog_order(
        plan.sort_by,
        relevance,
        columns,
    )  # validated enum, never user text
    sql = text(f"""
        SELECT
            {_catalog_select(columns, similarity)}
        FROM {CATALOG_VIEW} b
        {where_sql}
        ORDER BY {order_sql}
        LIMIT :limit
    """)
    try:
        with get_engine().connect() as conn:  # read-only
            rows = conn.execute(sql, params).mappings().all()  # catalog rows
            return [dict(row) for row in rows]  # plain dicts
    except SQLAlchemyError as exc:  # bad column type / DB down
        raise RetrievalError(f"Book catalog search failed: {exc}") from exc


def fetch_catalog_row(book_id: str) -> Optional[Dict[str, Any]]:  # one book from the MV
    """Return a single features.mv_books row (used for target_book_id references)."""
    columns = catalog_columns()  # cached MV shape
    sql = text(f"""
        SELECT
            {_catalog_select(columns, "NULL::double precision AS similarity")}
        FROM {CATALOG_VIEW} b
        WHERE b.book_id::text = :book_id
        LIMIT 1
    """)
    try:
        with get_engine().connect() as conn:  # read-only
            row = conn.execute(sql, {"book_id": str(book_id)}).mappings().first()  # one row
            return dict(row) if row is not None else None  # None => unknown id
    except SQLAlchemyError as exc:  # DB down
        raise RetrievalError(f"Failed to load catalog book {book_id}: {exc}") from exc


def find_book_with_embedding(
    vector_column: str = "embedding_minilm",
) -> Optional[str]:
    """Return one book ID with a non-null catalog representation."""
    vector_name = MV_VECTOR_COLUMNS.get(vector_column)
    if vector_name is None:
        raise ValueError(f"Unsupported vector column {vector_column!r}")

    sql = text(f"""
        SELECT b.book_id::text
        FROM {CATALOG_VIEW} b
        WHERE b.{vector_name} IS NOT NULL
        ORDER BY b.book_id
        LIMIT 1
    """)
    try:
        with get_engine().connect() as conn:
            value = conn.execute(sql).scalar()
            return str(value) if value is not None else None
    except SQLAlchemyError as exc:
        raise RetrievalError(
            f"Failed to find a book with {vector_column}: {exc}"
        ) from exc


def _catalog_select(columns: frozenset, similarity: str) -> str:  # SELECT list for one book
    """Build the column list, substituting typed NULLs for missing optional columns."""
    parts = [  # required columns, in reading order
        "b.book_id::text AS book_id",  # id as text for the frontend
        "b.title",  # MV title
        "b.authors",  # aggregated text[]
        "b.topics",  # aggregated text[]
        "b.description",  # full description
        "b.avg_rating",  # rating 0..5
    ]
    for column, fallback in CATALOG_OPTIONAL_COLUMNS.items():  # nullable extras
        source_column = _catalog_source_column(column)
        source = (
            f"b.{source_column}"
            if _has_catalog_column(columns, column)
            else fallback
        )  # real column or typed NULL
        parts.append(f"{source} AS {column}")  # same alias either way
    parts.append(similarity)  # similarity expression or a NULL literal
    return ",\n            ".join(parts)  # indented SQL fragment


def _unsupported_plan_fields(plan: "BookQuery", columns: frozenset) -> List[str]:  # MV gaps
    """Return the optional columns this plan needs but the MV does not have."""
    needed: List[str] = []  # columns the plan actually depends on
    if plan.min_price is not None or plan.max_price is not None:
        needed.append("price")  # price filter
    if plan.sort_by in ("price_asc", "price_desc"):
        needed.append("price")  # price ordering
    if plan.min_pages is not None or plan.max_pages is not None:
        needed.append("num_pages")  # page filter
    if plan.sort_by == "pages_desc":
        needed.append("num_pages")  # page ordering
    if plan.available_only:
        needed.append("is_available")  # stock filter
    if plan.sort_by == "ratings_desc":
        needed.append("num_ratings")  # most-reviewed ordering
    return [
        column for column in needed
        if not _has_catalog_column(columns, column)
    ]  # only the missing ones


def _catalog_order(
    sort_by: str,
    relevance: Optional[str],
    columns: frozenset,
) -> str:  # fixed ORDER BY text
    """Translate the validated sort enum into SQL; never interpolates user text."""
    if sort_by == "price_asc":  # cheapest first
        return "b.price ASC NULLS LAST, b.book_id"
    if sort_by == "price_desc":  # most expensive first
        return "b.price DESC NULLS LAST, b.book_id"
    if sort_by == "rating_desc":  # best rated
        return "b.avg_rating DESC NULLS LAST, b.book_id"
    if sort_by == "pages_desc":  # longest
        return (
            f"b.{_catalog_source_column('num_pages')} "
            "DESC NULLS LAST, b.book_id"
        )
    if sort_by == "ratings_desc":  # most reviewed
        return "b.num_ratings DESC NULLS LAST, b.avg_rating DESC NULLS LAST, b.book_id"
    if relevance is not None:  # semantic relevance
        return f"{relevance} ASC NULLS LAST, b.book_id"
    return "b.avg_rating DESC NULLS LAST, b.book_id"  # no query: best rated first


def _catalog_source_column(column: str) -> str:
    """Return the physical MV column for a public catalog field."""
    return CATALOG_SOURCE_COLUMNS.get(column, column)


def _has_catalog_column(columns: frozenset, column: str) -> bool:
    """Check whether a public catalog field exists in the materialized view."""
    return _catalog_source_column(column) in columns
