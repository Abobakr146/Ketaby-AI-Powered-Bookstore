"""
Database connection for the Ketaby Semantic Search module.

Creates one SQLAlchemy engine (psycopg v3 driver) from DATABASE_URL.
The settings are the same as in the Colab notebook (Cell 1).
This module only reads from the database; it never writes to it.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

from .config import DATABASE_URL

# The engine is created on first use and then reused (as in Colab Cell 1).
_engine = None


def get_engine() -> Engine:
    """Return the shared SQLAlchemy engine, creating it on first call."""
    global _engine

    if _engine is None:
        if not DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL is not set. Add it to the .env file in the "
                "project root (see .env.example)."
            )

        # Parse the URL and force the psycopg v3 driver, as in Colab.
        url = make_url(DATABASE_URL).set(drivername="postgresql+psycopg")

        _engine = create_engine(
            url,
            connect_args={"prepare_threshold": None},  # same setting as Colab
            pool_pre_ping=True,                        # same setting as Colab
        )

    return _engine


def safe_message(error: Exception) -> str:
    """
    Return the first line of an error message with the password hidden.
    Use this when printing connection errors so the password never appears.
    """
    message = str(error)
    password = make_url(DATABASE_URL).password if DATABASE_URL else None

    if password:
        message = message.replace(password, "***")

    return message.splitlines()[0] if message else ""


def check_connection() -> int:
    """
    Run a simple SELECT 1 to confirm the database connection works.
    Returns 1 if the connection succeeds. Raises an error otherwise.
    """
    with get_engine().connect() as conn:
        return conn.execute(text("SELECT 1")).scalar()