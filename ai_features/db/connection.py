"""Shared read-only database connection for AI features.

The OLAP database exposes a curated `features` schema with four
materialized views:

    features.mv_books
    features.mv_users
    features.mv_user_book_state
    features.mv_book_interactions

This module owns the ONE SQLAlchemy engine every feature should reuse.

Why not reuse semantic_search.database?
    Importing `semantic_search.database` first imports the `semantic_search`
    package, whose __init__.py loads the SentenceTransformer model at import
    time. Features that only need catalog/profile data should not pay that
    cost, so this module creates its own lightweight engine.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url

# DATABASE_URL currently lives in ai_features/.env (not the repo-root .env).
# Load it explicitly so the engine works no matter which folder starts the
# process. A repo-root .env is accepted as a fallback.
#
# load_dotenv() never overrides a variable already set in the process, so a
# real system environment variable still takes priority.
_AI_FEATURES_ENV = Path(__file__).resolve().parents[1] / ".env"
_REPO_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"

load_dotenv(_AI_FEATURES_ENV)
load_dotenv(_REPO_ROOT_ENV)

ENV_DATABASE_URL = "DATABASE_URL"


class DatabaseConfigError(Exception):
    """DATABASE_URL is missing or cannot be used."""


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the shared SQLAlchemy engine (created once per process)."""
    url = (os.getenv(ENV_DATABASE_URL) or "").strip()
    if not url:
        raise DatabaseConfigError(
            "DATABASE_URL is not set. Add it to ai_features/.env."
        )

    # Force psycopg v3, the same driver used by semantic_search, and keep its
    # connection settings. The password is never printed.
    #
    # default_transaction_read_only=on is a safety net: AI features only run
    # SELECTs against OLAP, so an accidental write fails instead of changing
    # analytics data.
    return create_engine(
        make_url(url).set(drivername="postgresql+psycopg"),
        connect_args={
            "prepare_threshold": None,
            "options": "-c default_transaction_read_only=on",
        },
        pool_pre_ping=True,
    )