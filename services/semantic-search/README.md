# Semantic search service (from aliragy-patch-2)

`semantic_search/` embeds a query with `sentence-transformers/all-MiniLM-L6-v2`
and finds the best-matching book chunk per book in Supabase
(`vector_schema.book_vectors`, pgvector `<=>` distance), joining
`public.books` for titles. Read-only; needs a real `DATABASE_URL` in a
repo-root `.env` (see their `config.py`).

```bash
pip install -r requirements.txt   # sentence-transformers, pandas, sqlalchemy, psycopg, dotenv (heavy)
python run_example.py             # or test_import.py
```

Status in the monorepo: kept as a standalone optional service. It is
**not** wired into `apps/api` yet — the storefront concierge currently
uses keyword scoring over the loaded catalogue
(`apps/web/src/services/recommend.js`). Wiring it up means exposing an
endpoint/mutation in Django that calls `semantic_search()` (and
extracting the model load out of import time) once the Supabase
connection is available.
