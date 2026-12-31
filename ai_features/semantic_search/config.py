"""
Configuration for the Ketaby Semantic Search module.

Loads the local .env files and exposes the settings used by the other files.
The vector embeddings live in Supabase, so in the Django API (where the main
DATABASE_URL may point at the local Docker/SQLite catalog) this module picks
SUPABASE_DATABASE_URL as a fallback. SEMANTIC_SEARCH_DATABASE_URL overrides
both when a dedicated connection string is needed.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# ai_features/.env (legacy location) and the repository root .env.
AI_FEATURES_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = AI_FEATURES_ROOT.parent
load_dotenv(AI_FEATURES_ROOT / ".env")
load_dotenv(REPO_ROOT / ".env")

# Dedicated override first, then the Supabase connection string that holds
# vector_schema.book_vectors, then a generic DATABASE_URL (e.g. an all-in-one
# Supabase deployment).
DATABASE_URL = (
    os.getenv("SEMANTIC_SEARCH_DATABASE_URL")
    or os.getenv("SUPABASE_DATABASE_URL")
    or os.getenv("DATABASE_URL")
)

# Embedding model used for the query (same model as the stored embeddings).
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
