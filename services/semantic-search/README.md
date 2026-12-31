# Semantic search service

Standalone optional service inside the Ketaby monorepo (`services/semantic-search/`). It is wired into `apps/api` through the GraphQL `semanticSearch` query (`apps/api/apps/catalog/services/semantic_search.py`) and powers the storefront Discover search and Book Finder. If the service/dependencies are unavailable, the storefront falls back to keyword scoring (`apps/web/src/services/recommend.js`).


A standalone Python module that finds the books most relevant to a natural-language query. It is part of the Ketaby project and is designed to be imported by other modules.

## What it does

Given a text query, the module:

1. Converts the query into an embedding with `sentence-transformers/all-MiniLM-L6-v2`.
2. Compares it, using cosine similarity, with the book chunk embeddings that are **already stored** in Supabase (PostgreSQL with pgvector).
3. Scores each book by the average similarity of its 15 most similar chunks, drops books below the similarity threshold (default `0.30`), and ranks the rest by that average.

### Important: stored embeddings

This module **uses the existing MiniLM embeddings** in `vector_schema.book_vectors` (column `embedding_minilm`). It **does not generate, update, or modify** any stored embeddings, and it does not change the database schema. Only the query text is embedded, in memory, at search time. The module runs `SELECT` queries only.

## Project structure

```
ketaby-semantic-search/
├── .env                  # Your local DATABASE_URL (never committed)
├── .env.example          # Placeholder showing the required variable
├── .gitignore            # Keeps .env, .venv and caches out of Git
├── requirements.txt      # Python dependencies
├── README.md             # This file
├── run_example.py        # Local script: tests the connection and runs one search
└── semantic_search/      # The importable package
    ├── __init__.py       # Exposes semantic_search
    ├── config.py         # Loads .env; holds DATABASE_URL and MODEL_NAME
    ├── database.py       # Shared SQLAlchemy engine and connection check
    └── search.py         # Loads the model and implements semantic_search()
```

## Prerequisites

- Python 3.12 (the project is set up for Python 3.12.10)
- A `DATABASE_URL` for the Ketaby Supabase database. Ask the project owner; never share it in chat, email, or Git.
- Internet access:
  - to reach Supabase, and
  - on the first run only, to download the model from Hugging Face.

## Installation

Run these commands from the project root.

**1. Create and activate a virtual environment** (skip if `.venv` already exists)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

On macOS or Linux, activate with `source .venv/bin/activate` instead.

**2. Install the dependencies**

```powershell
pip install -r requirements.txt
```

## Configuration (`.env`)

The database URL is read from a local `.env` file, loaded with `python-dotenv`.

1. Copy the template:

   ```powershell
   copy .env.example .env
   ```

   On macOS or Linux, use `cp .env.example .env`.

2. Open `.env` and replace the placeholder with the real value:

   ```
   DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/DATABASE
   ```

   If the password contains special characters, it must be URL-encoded.

Safety rules:

- **Never commit `.env`.** It is listed in `.gitignore`. After creating it, run `git status` and confirm that `.env` does not appear.
- **Never paste the URL** into chat, screenshots, issues, or code.
- Only `.env.example`, which contains no real values, belongs in Git.
- If `DATABASE_URL` is already set in your system environment, that value takes priority over `.env`.

## Test the connection and run the example

From the project root, with the virtual environment active:

```powershell
python run_example.py
```

The script:

1. Tests the database connection with `SELECT 1`.
2. Runs one real search query and prints the results.

The first run is slower because the model is loaded (and downloaded the first time). If an error occurs, the script prints the error type and the first line of the message with the password hidden. It never prints `DATABASE_URL`.

## Using the function

Run your code from the project root, or make sure the `semantic_search` folder is on Python's import path.

```python
from semantic_search import semantic_search

results = semantic_search("How can thermal behavior affect machine tool precision?", top_k=5)
print(results[["book_id", "book_name", "similarity"]])
```

### Function signature

```python
semantic_search(
    query: str,
    top_k: int = 5,
    similarity_threshold: float = 0.30,
) -> pd.DataFrame
```

| Parameter | Description |
|---|---|
| `query` | The search text. |
| `top_k` | Maximum number of books to return (default 5). |
| `similarity_threshold` | Minimum average similarity for a book to be returned (default 0.30). |

### Returned DataFrame

| Column | Description |
|---|---|
| `book_id` | ID of the book in `public.books`. |
| `book_name` | Title of the book. |
| `chunk_title` | Label of the best matching chunk (for example, `Chunk 279`). |
| `chunk_text` | Text of the best matching chunk. |
| `similarity` | Cosine similarity (`1 - cosine distance`); higher means more similar. |

Rows are ordered by `similarity`, highest first. Each row is a different book.

## How the search works

- **Model:** `sentence-transformers/all-MiniLM-L6-v2`, loaded lazily once on the first search. The query embedding is normalized (`normalize_embeddings=True`).
- **Data:** `vector_schema.book_vectors` (column `embedding_minilm`, `vector(384)`), joined to `public.books` on `book_id`.
- **Ranking:** every chunk is scored by cosine similarity (`<=>`), the top 15 chunks per book are averaged (or all chunks if fewer than 15), books below `similarity_threshold` are excluded, and the best matching chunk is returned as evidence. In the API, Arabic queries are translated to English before embedding.
- **Connection:** SQLAlchemy with the `psycopg` (v3) driver, `prepare_threshold=None` and `pool_pre_ping=True`. One engine is shared across calls. `SEMANTIC_SEARCH_DATABASE_URL`, `SUPABASE_DATABASE_URL`, or `DATABASE_URL` is used (in that order); IPv6-only Supabase direct hosts fall back to the Supavisor pooler automatically.

## Known limitations

These are documented rather than changed:

- **One row per book.** The database currently holds 10 books, so at most 10 rows are returned, even if `top_k` is larger.
- **Threshold trade-off.** Queries unrelated to the books are filtered out by the similarity threshold, but a valid query with unusually low lexical overlap can also return few/zero results; the storefront falls back to keyword matching when the semantic API is unavailable.
- **Validation at the API boundary.** Empty queries, limits, and thresholds are validated in the Django bridge rather than in this standalone function.
- **Long chunks.** MiniLM reads at most 256 tokens, so the stored embeddings likely represent only the beginning of each chunk.
- **Startup time.** The first search loads the model, which takes time and needs internet access on the first run.
- **No timeout or read-only mode.** The code does not set a query timeout or a read-only transaction. It issues only `SELECT` statements.

## Troubleshooting

| Problem | Likely cause |
|---|---|
| `DATABASE_URL is not set` | `.env` is missing, is not in the project root, or has no `DATABASE_URL` line. |
| `Connection failed` | Wrong URL or password, or the database is not reachable from your network. |
| `ModuleNotFoundError: semantic_search` | The script is not being run from the project root. |
| Slow first start | The model is being downloaded and loaded. |