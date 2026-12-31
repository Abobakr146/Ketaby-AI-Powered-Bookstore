"""
Semantic Search for the Ketaby project.

It converts the user's query into an embedding with all-MiniLM-L6-v2 and ranks
books using the existing embedding_minilm vectors stored in
vector_schema.book_vectors.

Ranking (Top-15 Average Similarity):
    1. Every chunk is scored with cosine similarity to the query.
    2. For each book, its 15 most similar chunks are selected (all of them,
       if the book has fewer than 15).
    3. The book's score is the average similarity of those chunks.
    4. Books whose average similarity is below similarity_threshold are
       excluded.
    5. The remaining books are ranked by that average, highest first.

Nothing is written to the database and no embeddings are generated for the
stored books. Only the query text is embedded, in memory.
"""

try:
    import pandas as pd
except ImportError:  # pragma: no cover - optional until search is called
    pd = None

try:
    from sentence_transformers import SentenceTransformer
except ImportError:  # pragma: no cover - optional until search is called
    SentenceTransformer = None

from .config import MODEL_NAME

try:
    from .database import get_engine
except ImportError:  # pragma: no cover - sqlalchemy/psycopg not installed
    get_engine = None

# Loaded lazily on the first search so importing the package stays cheap and
# Django can start even when the optional ML dependencies are missing.
semantic_model = None

# Number of most similar chunks per book that are averaged to score the book.
TOP_CHUNKS_PER_BOOK = 15


def _get_model():
    global semantic_model
    if semantic_model is None:
        if SentenceTransformer is None:
            raise ImportError(
                "sentence-transformers is required for semantic search. "
                "Install the semantic-search requirements."
            )
        semantic_model = SentenceTransformer(MODEL_NAME)
    return semantic_model


def _get_engine():
    global get_engine
    if get_engine is None:
        from .database import get_engine as imported_get_engine

        get_engine = imported_get_engine
    return get_engine()


# ---------- Semantic Search Function ----------
def semantic_search(
    query: str,
    top_k: int = 5,
    similarity_threshold: float = 0.30,
):
    # Arabic queries are translated to English before embedding (cached).
    try:
        from ai_features.translation import translate_to_english
    except ImportError:  # pragma: no cover - repo root not on sys.path
        translate_to_english = None

    if translate_to_english is not None:
        query = translate_to_english(query)

    if pd is None:
        raise ImportError(
            "pandas is required for semantic search. "
            "Install the semantic-search requirements."
        )

    model = _get_model()

    # 1. Convert the user's query into an embedding
    query_embedding = model.encode(
        query,
        normalize_embeddings=True
    ).tolist()

    # 2. Convert embedding to PostgreSQL vector format
    query_vector = "[" + ",".join(
        f"{value:.6f}" for value in query_embedding
    ) + "]"

    # 3. Rank books by the average similarity of their top chunks
    from sqlalchemy import text

    sql = text("""
        WITH scored AS (
            -- Cosine similarity between the query and every chunk
            SELECT
                bv.book_id,
                bv.chunk_title,
                bv.chunk_text,
                1 - (bv.embedding_minilm <=> CAST(:query_vector AS vector))
                    AS similarity
            FROM vector_schema.book_vectors bv
        ),
        ranked AS (
            -- Rank the chunks inside each book, most similar first
            SELECT
                scored.*,
                ROW_NUMBER() OVER (
                    PARTITION BY book_id
                    ORDER BY similarity DESC NULLS LAST
                ) AS chunk_rank
            FROM scored
        ),
        top_chunks AS (
            -- Keep the top N chunks per book (all of them if fewer than N)
            SELECT *
            FROM ranked
            WHERE chunk_rank <= :chunks_per_book
        ),
        book_scores AS (
            -- Book score = average similarity of its top chunks
            SELECT
                book_id,
                AVG(similarity) AS avg_similarity
            FROM top_chunks
            GROUP BY book_id
        ),
        best_chunks AS (
            -- The single most similar chunk of each book (shown as evidence)
            SELECT book_id, chunk_title, chunk_text
            FROM top_chunks
            WHERE chunk_rank = 1
        )
        SELECT
            b.book_id,
            b.book_name,
            bc.chunk_title,
            bc.chunk_text,
            bs.avg_similarity AS similarity
        FROM book_scores bs
        JOIN best_chunks bc
            ON bc.book_id = bs.book_id
        JOIN public.books b
            ON b.book_id = bs.book_id
        WHERE bs.avg_similarity >= :similarity_threshold
        ORDER BY bs.avg_similarity DESC
        LIMIT :top_k;
    """)

    # 4. Execute read-only query
    with _get_engine().connect() as conn:
        results = conn.execute(
            sql,
            {
                "query_vector": query_vector,
                "chunks_per_book": TOP_CHUNKS_PER_BOOK,
                "similarity_threshold": similarity_threshold,
                "top_k": top_k
            }
        ).fetchall()

    # 5. Return results as DataFrame
    return pd.DataFrame(
        results,
        columns=[
            "book_id",
            "book_name",
            "chunk_title",
            "chunk_text",
            "similarity"
        ]
    )
