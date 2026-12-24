"""
Semantic Search for the Ketaby project.

This is a direct port of the search function from the Colab notebook (Cell 38).
It converts the user's query into an embedding with all-MiniLM-L6-v2 and
returns the best matching chunk from each book, using the existing
embedding_minilm vectors stored in vector_schema.book_vectors.

Nothing is written to the database and no embeddings are generated for the
stored books. Only the query text is embedded, in memory.
"""

import pandas as pd
from sentence_transformers import SentenceTransformer
from sqlalchemy import text

from .config import MODEL_NAME
from .database import get_engine
from ai_features.translation import translate_to_english  # Arabic query -> English

# Load the model once, when this module is first imported.
semantic_model = SentenceTransformer(MODEL_NAME)


# ---------- Semantic Search Function ----------
def semantic_search(query: str, top_k: int = 5) -> pd.DataFrame:

    query = translate_to_english(query)
    
    # 1. Convert the user's query into an embedding
    query_embedding = semantic_model.encode(
        query,
        normalize_embeddings=True
    ).tolist()

    # 2. Convert embedding to PostgreSQL vector format
    query_vector = "[" + ",".join(
        f"{value:.6f}" for value in query_embedding
    ) + "]"

    # 3. Retrieve the best matching chunk from each book
    sql = text("""
        WITH best_chunks AS (
            SELECT DISTINCT ON (bv.book_id)
                bv.book_id,
                bv.chunk_title,
                bv.chunk_text,
                1 - (bv.embedding_minilm <=> CAST(:query_vector AS vector))
                    AS similarity
            FROM vector_schema.book_vectors bv
            ORDER BY
                bv.book_id,
                bv.embedding_minilm <=> CAST(:query_vector AS vector)
        )
        SELECT
            b.book_id,
            b.book_name,
            bc.chunk_title,
            bc.chunk_text,
            bc.similarity
        FROM best_chunks bc
        JOIN public.books b
            ON b.book_id = bc.book_id
        ORDER BY bc.similarity DESC
        LIMIT :top_k;
    """)

    # 4. Execute read-only query
    with get_engine().connect() as conn:
        results = conn.execute(
            sql,
            {
                "query_vector": query_vector,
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