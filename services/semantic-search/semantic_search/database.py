"""
Database connection for the Ketaby Semantic Search module.

Creates one SQLAlchemy engine (psycopg v3 driver) from DATABASE_URL.
This module only reads from the database; it never writes to it.
"""

import socket
from urllib.parse import quote

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

from .config import DATABASE_URL

# The engine is created on first use and then reused.
_engine = None
# Cache the resolved pooler URL after the first Supabase discovery.
_resolved_url = None

# Supabase direct database hosts (db.<ref>.supabase.co) are IPv6-only. On
# IPv4-only networks they fail DNS resolution; the Supavisor pooler on 6543 is
# reachable over IPv4. Same discovery as the Supabase catalog importer.
_POOLER_REGIONS = [
    "eu-west-1", "us-east-1", "us-east-2", "us-west-1", "us-west-2",
    "ca-central-1", "eu-west-2", "eu-west-3", "eu-central-1",
    "eu-central-2", "eu-north-1", "ap-southeast-1", "ap-southeast-2",
    "ap-northeast-1", "ap-northeast-2", "ap-south-1", "sa-east-1",
    "af-south-1", "me-central-1", "ap-southeast-3",
]


def _is_supabase_direct(parsed_url):
    host = parsed_url.host or ""
    parts = host.split(".")
    return len(parts) == 4 and parts[0] == "db" and parts[2] == "supabase" and parts[3] == "co"


def _tcp_reachable(host, port, timeout=2.0):
    if not host:
        return False
    try:
        with socket.create_connection((host, port or 5432), timeout=timeout):
            return True
    except OSError:
        return False


def _discover_pooler_url(parsed_url, ref):
    """Return a working Supavisor URL for the Supabase project, or None."""
    import psycopg

    password = parsed_url.password or ""
    for region in _POOLER_REGIONS:
        for prefix in ("aws-0", "aws-1"):
            host = f"{prefix}-{region}.pooler.supabase.com"
            try:
                with psycopg.connect(
                    host=host,
                    port=6543,
                    user=f"postgres.{ref}",
                    password=password,
                    dbname="postgres",
                    connect_timeout=3,
                    prepare_threshold=None,
                ):
                    pass
            except Exception:
                continue
            user = quote(f"postgres.{ref}", safe="")
            return (
                f"postgresql://{user}:{quote(password, safe='')}"
                f"@{host}:6543/postgres"
            )
    return None


def _resolve_database_url(url):
    """Resolve an IPv6-only Supabase direct URL to a reachable pooler URL."""
    global _resolved_url

    if not url:
        return url
    if _resolved_url is not None:
        return _resolved_url

    parsed = make_url(url)
    if _is_supabase_direct(parsed):
        if not _tcp_reachable(parsed.host, parsed.port or 5432):
            ref = (parsed.host or "").split(".")[1]
            pooler_url = _discover_pooler_url(parsed, ref)
            if pooler_url:
                _resolved_url = pooler_url
                return pooler_url

    _resolved_url = url
    return url


def get_engine() -> Engine:
    """Return the shared SQLAlchemy engine, creating it on first call."""
    global _engine

    if _engine is None:
        if not DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL is not set. Add DATABASE_URL (or "
                "SUPABASE_DATABASE_URL) to the repository .env file."
            )

        url = make_url(_resolve_database_url(DATABASE_URL)).set(
            drivername="postgresql+psycopg"
        )

        _engine = create_engine(
            url,
            connect_args={"prepare_threshold": None},
            pool_pre_ping=True,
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
