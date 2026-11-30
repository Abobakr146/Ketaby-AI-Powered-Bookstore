"""
Local test script for the Ketaby Semantic Search module.

Step 1: check the database connection.
Step 2: run one real semantic search query and print the results.

Run it from the project root:  python run_example.py
"""

import sys

from semantic_search import semantic_search
from semantic_search.database import check_connection, safe_message

# The same test query used in the Colab notebook (Cell 39).
EXAMPLE_QUERY = "How can thermal behavior affect the precision of manufacturing processes?"
TOP_K = 5


def main() -> None:
    # ---------- Step 1: test the database connection ----------
    print("Step 1: Testing the database connection...")
    try:
        result = check_connection()
        print(f"Connection successful. SELECT 1 returned: {result}\n")
    except Exception as error:
        print("Connection failed.")
        print("Error type:", type(error).__name__)
        print("Error message (first line, password hidden):", safe_message(error))
        sys.exit(1)

    # ---------- Step 2: run one real semantic search ----------
    print("Step 2: Running semantic search...")
    print(f'Query: "{EXAMPLE_QUERY}"  |  top_k = {TOP_K}\n')
    try:
        results = semantic_search(EXAMPLE_QUERY, top_k=TOP_K)
    except Exception as error:
        print("Search failed.")
        print("Error type:", type(error).__name__)
        print("Error message (first line, password hidden):", safe_message(error))
        sys.exit(1)

    print(f"Rows returned: {len(results)}\n")

    # Summary table (the chunk text is shown separately below)
    summary = results[["book_id", "book_name", "chunk_title", "similarity"]].copy()
    summary["similarity"] = summary["similarity"].astype(float).round(4)
    print(summary.to_string(index=False, max_colwidth=70))

    # Short preview of the best chunk of each book
    for position, (_, row) in enumerate(results.iterrows(), start=1):
        preview = " ".join((row["chunk_text"] or "").split())[:300]
        print(f"\n--- Result {position} ---")
        print("Book:", row["book_name"])
        print("Score:", round(float(row["similarity"]), 4))
        print("Chunk:", preview)


if __name__ == "__main__":
    main()