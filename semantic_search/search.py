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

import pandas as pd
from sentence_transformers import SentenceTransformer
from sqlalchemy import text

from .config import MODEL_NAME
from .database import get_engine

# Load the model once, when this module is first imported.
semantic_model = SentenceTransformer(MODEL_NAME)

# Number of most similar chunks per book that are averaged to score the book.
TOP_CHUNKS_PER_BOOK = 15


# ---------- Semantic Search Function ----------
def semantic_search(
    query: str,
    top_k: int = 5,
    similarity_threshold: float = 0.30
) -> pd.DataFrame:

    # 1. Convert the user's query into an embedding
    query_embedding = semantic_model.encode(
        query,
        normalize_embeddings=True
    ).tolist()

    # 2. Convert embedding to PostgreSQL vector format
    query_vector = "[" + ",".join(
        f"{value:.6f}" for value in query_embedding
    ) + "]"

    # 3. Rank books by the average similarity of their top chunks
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
    with get_engine().connect() as conn:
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
