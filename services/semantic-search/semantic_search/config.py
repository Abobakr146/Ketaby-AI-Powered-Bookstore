"""
Configuration for the Ketaby Semantic Search module.

Loads the local .env files and exposes the settings used by the other files.
The vector embeddings live in Supabase, so a Supabase connection string is
accepted as a fallback when DATABASE_URL is not set.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# The service folder (services/semantic-search) and the repository root.
SERVICE_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = SERVICE_ROOT.parent.parent
load_dotenv(SERVICE_ROOT / ".env")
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
