"""Persistence layer for the Reading Coach agent.

Uses a WRITABLE engine (COACH_DATABASE_URL, falling back to DATABASE_URL).
The shared ai_features.db.connection engine is read-only and is not used here.

Assumed schema (public):
    users(id, preferred_language, monthly_books_goal, goal_updated_at)
    books(book_id, book_name, total_pages)
    books_authors(book_id, author_id), authors(author_id, author)
    user_book_state(user_id, book_id, purchased, completed, in_cart,
                    wishlist_added, current_page, purchased_at,
                    last_read_at, completed_at)
    reading_sessions(id, user_id, book_id, pages_read, duration_minutes,
                     session_date)
    agent_plans(id, user_id, book_id, plan_type, new_monthly_goal,
                daily_pages_target, duration_days, status, created_at)
    agent_logs(id, user_id, message_sent, action_taken, created_at, signals,
               trace, run_status)
    agent_interventions(id, user_id, strategy, hypothesis, created_at,
                        check_after_at, outcome, measured_at, related_plan_id)
    notifications(id, user_id, message, agent_log_id, cta, cta_target_id,
                  status, created_at)

Table names live in one block below so they can be adjusted in one place.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

_AI_FEATURES_ENV = Path(__file__).resolve().parents[1] / ".env"
_REPO_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(_AI_FEATURES_ENV)
load_dotenv(_REPO_ROOT_ENV)

ENV_COACH_DATABASE_URL = "COACH_DATABASE_URL"
ENV_DATABASE_URL = "DATABASE_URL"

# ---------------------------------------------------------------------------
# Table names (single place to adjust to the real schema)
# ---------------------------------------------------------------------------
USERS = "public.users"
BOOKS = "public.books"
BOOKS_AUTHORS = "public.books_authors"
AUTHORS = "public.authors"
USER_BOOK_STATE = "public.user_book_state"
READING_SESSIONS = "public.reading_sessions"
AGENT_PLANS = "public.agent_plans"
AGENT_LOGS = "public.agent_logs"
AGENT_INTERVENTIONS = "public.agent_interventions"
NOTIFICATIONS = "public.notifications"

# Correlated authors array for any query that aliases books as `b`.
_AUTHORS_ARRAY = f"""
COALESCE((
    SELECT array_agg(a.author ORDER BY a.author)
    FROM {BOOKS_AUTHORS} ba
    JOIN {AUTHORS} a ON a.author_id = ba.author_id
    WHERE ba.book_id = b.book_id
), ARRAY[]::text[]) AS authors
"""


class CoachDatabaseConfigError(Exception):
    """COACH_DATABASE_URL / DATABASE_URL is missing."""


class CoachDBError(Exception):
    """A coach database query failed."""


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Writable SQLAlchemy engine for the coach tables (created once)."""
    url = (os.getenv(ENV_COACH_DATABASE_URL) or os.getenv(ENV_DATABASE_URL) or "").strip()
    if not url:
        raise CoachDatabaseConfigError(
            "COACH_DATABASE_URL (or DATABASE_URL) is not set. Add it to ai_features/.env."
        )
    # No default_transaction_read_only here: tools need INSERT/UPDATE.
    return create_engine(
        make_url(url).set(drivername="postgresql+psycopg"),
        connect_args={"prepare_threshold": None},
        pool_pre_ping=True,
    )


def _fetch_all(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    try:
        with get_engine().connect() as conn:
            rows = conn.execute(text(sql), params or {}).mappings().all()
            return [dict(row) for row in rows]
    except CoachDatabaseConfigError:
        raise
    except SQLAlchemyError as exc:
        raise CoachDBError(f"Database query failed: {exc}") from exc


def _fetch_one(sql: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    try:
        with get_engine().connect() as conn:
            row = conn.execute(text(sql), params or {}).mappings().first()
            return dict(row) if row is not None else None
    except CoachDatabaseConfigError:
        raise
    except SQLAlchemyError as exc:
        raise CoachDBError(f"Database query failed: {exc}") from exc


def _execute(sql: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Run one write statement in a transaction, returning RETURNING row if any."""
    try:
        with get_engine().begin() as conn:
            result = conn.execute(text(sql), params or {})
            if not result.returns_rows:
                return None
            row = result.mappings().first()
            return dict(row) if row is not None else None
    except CoachDatabaseConfigError:
        raise
    except SQLAlchemyError as exc:
        raise CoachDBError(f"Database write failed: {exc}") from exc


def _jsonb(value: Any, default: Any = None) -> str | None:
    if value is None:
        value = default
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Users / books
# ---------------------------------------------------------------------------


def get_user_profile(user_id: int) -> dict[str, Any] | None:
    return _fetch_one(
        f"""
        SELECT id AS user_id, monthly_books_goal, goal_updated_at,
               preferred_language
        FROM {USERS}
        WHERE id = :user_id
        """,
        {"user_id": user_id},
    )


def get_book(book_id: int) -> dict[str, Any] | None:
    return _fetch_one(
        f"""
        SELECT b.book_id, b.book_name AS title,
               COALESCE(b.total_pages, 0) AS total_pages,
               {_AUTHORS_ARRAY}
        FROM {BOOKS} b
        WHERE b.book_id = :book_id
        """,
        {"book_id": book_id},
    )


def get_book_state(user_id: int, book_id: int) -> dict[str, Any] | None:
    return _fetch_one(
        f"""
        SELECT s.book_id, b.book_name AS title,
               COALESCE(b.total_pages, 0) AS total_pages,
               s.purchased, s.completed, s.in_cart, s.wishlist_added,
               COALESCE(s.current_page, 0) AS current_page,
               s.purchased_at, s.last_read_at, s.completed_at
        FROM {USER_BOOK_STATE} s
        JOIN {BOOKS} b ON b.book_id = s.book_id
        WHERE s.user_id = :user_id AND s.book_id = :book_id
        """,
        {"user_id": user_id, "book_id": book_id},
    )


def get_unfinished_books(user_id: int, limit: int = 50) -> list[dict[str, Any]]:
    """Purchased, not-completed books that still have pages left."""
    return _fetch_all(
        f"""
        SELECT s.book_id, b.book_name AS title,
               COALESCE(b.total_pages, 0) AS total_pages,
               COALESCE(s.current_page, 0) AS current_page,
               s.last_read_at, s.purchased_at, s.completed_at,
               {_AUTHORS_ARRAY}
        FROM {USER_BOOK_STATE} s
        JOIN {BOOKS} b ON b.book_id = s.book_id
        WHERE s.user_id = :user_id
          AND s.purchased IS TRUE
          AND COALESCE(s.completed, FALSE) = FALSE
          AND COALESCE(b.total_pages, 0) > 0
          AND COALESCE(s.current_page, 0) < b.total_pages
        ORDER BY s.last_read_at DESC NULLS LAST,
                 s.purchased_at DESC NULLS LAST,
                 s.book_id
        LIMIT :limit
        """,
        {"user_id": user_id, "limit": limit},
    )


def get_wishlist(user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    return _fetch_all(
        f"""
        SELECT s.book_id, b.book_name AS title,
               COALESCE(b.total_pages, 0) AS total_pages,
               {_AUTHORS_ARRAY}
        FROM {USER_BOOK_STATE} s
        JOIN {BOOKS} b ON b.book_id = s.book_id
        WHERE s.user_id = :user_id
          AND s.wishlist_added IS TRUE
          AND COALESCE(s.purchased, FALSE) = FALSE
        ORDER BY s.book_id
        LIMIT :limit
        """,
        {"user_id": user_id, "limit": limit},
    )


def get_cart(user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    return _fetch_all(
        f"""
        SELECT s.book_id, b.book_name AS title,
               COALESCE(b.total_pages, 0) AS total_pages,
               {_AUTHORS_ARRAY}
        FROM {USER_BOOK_STATE} s
        JOIN {BOOKS} b ON b.book_id = s.book_id
        WHERE s.user_id = :user_id
          AND s.in_cart IS TRUE
          AND COALESCE(s.purchased, FALSE) = FALSE
        ORDER BY s.book_id
        LIMIT :limit
        """,
        {"user_id": user_id, "limit": limit},
    )


def get_completed_books_in_range(
    user_id: int, start_date: date, end_date: date
) -> list[dict[str, Any]]:
    """Books completed inside [start_date, end_date] (UTC calendar days)."""
    return _fetch_all(
        f"""
        SELECT s.book_id, b.book_name AS title, s.completed_at
        FROM {USER_BOOK_STATE} s
        JOIN {BOOKS} b ON b.book_id = s.book_id
        WHERE s.user_id = :user_id
          AND s.completed_at IS NOT NULL
          AND (s.completed_at AT TIME ZONE 'UTC')::date >= :start_date
          AND (s.completed_at AT TIME ZONE 'UTC')::date <= :end_date
        ORDER BY s.completed_at
        """,
        {"user_id": user_id, "start_date": start_date, "end_date": end_date},
    )


# ---------------------------------------------------------------------------
# Reading sessions
# ---------------------------------------------------------------------------


def get_reading_sessions(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[dict[str, Any]]:
    """Sessions in [start_date, end_date], ordered oldest first."""
    sql = f"""
        SELECT id, user_id, book_id, pages_read, duration_minutes,
               session_date
        FROM {READING_SESSIONS}
        WHERE user_id = :user_id
    """
    params: dict[str, Any] = {"user_id": user_id}
    if start_date is not None:
        sql += " AND session_date >= :start_date"
        params["start_date"] = start_date
    if end_date is not None:
        sql += " AND session_date <= :end_date"
        params["end_date"] = end_date
    sql += " ORDER BY session_date ASC, id ASC"
    return _fetch_all(sql, params)


def get_last_reading_sessions(
    user_id: int, n: int, as_of: date
) -> list[dict[str, Any]]:
    """The user's N most recent sessions on/before as_of (newest first)."""
    return _fetch_all(
        f"""
        SELECT id, user_id, book_id, pages_read, duration_minutes,
               session_date
        FROM {READING_SESSIONS}
        WHERE user_id = :user_id
          AND session_date <= :as_of
        ORDER BY session_date DESC, id DESC
        LIMIT :limit
        """,
        {"user_id": user_id, "as_of": as_of, "limit": n},
    )


def get_latest_last_read_at(user_id: int) -> datetime | None:
    row = _fetch_one(
        f"""
        SELECT MAX(last_read_at) AS last_read_at
        FROM {USER_BOOK_STATE}
        WHERE user_id = :user_id
        """,
        {"user_id": user_id},
    )
    return row.get("last_read_at") if row else None


# ---------------------------------------------------------------------------
# Plans
# ---------------------------------------------------------------------------


def get_plan(user_id: int, plan_id: int) -> dict[str, Any] | None:
    return _fetch_one(
        f"""
        SELECT id, user_id, book_id, plan_type, new_monthly_goal,
               daily_pages_target, duration_days, status, created_at
        FROM {AGENT_PLANS}
        WHERE id = :plan_id AND user_id = :user_id
        """,
        {"plan_id": plan_id, "user_id": user_id},
    )


def insert_plan(
    *,
    user_id: int,
    book_id: int | None,
    plan_type: str,
    daily_pages_target: int | None,
    duration_days: int | None,
    new_monthly_goal: int | None,
    created_at: datetime,
) -> dict[str, Any]:
    row = _execute(
        f"""
        INSERT INTO {AGENT_PLANS}
            (user_id, book_id, plan_type, new_monthly_goal,
             daily_pages_target, duration_days, status, created_at)
        VALUES
            (:user_id, :book_id, :plan_type, :new_monthly_goal,
             :daily_pages_target, :duration_days, 'proposed', :created_at)
        RETURNING id, user_id, book_id, plan_type, new_monthly_goal,
                  daily_pages_target, duration_days, status, created_at
        """,
        {
            "user_id": user_id,
            "book_id": book_id,
            "plan_type": plan_type,
            "new_monthly_goal": new_monthly_goal,
            "daily_pages_target": daily_pages_target,
            "duration_days": duration_days,
            "created_at": created_at,
        },
    )
    assert row is not None
    return row


# ---------------------------------------------------------------------------
# Interventions
# ---------------------------------------------------------------------------


def insert_intervention(
    *,
    user_id: int,
    strategy: str,
    hypothesis: str,
    created_at: datetime,
    check_after_at: datetime,
    related_plan_id: int | None = None,
) -> dict[str, Any]:
    row = _execute(
        f"""
        INSERT INTO {AGENT_INTERVENTIONS}
            (user_id, strategy, hypothesis, created_at, check_after_at,
             outcome, measured_at, related_plan_id)
        VALUES
            (:user_id, :strategy, :hypothesis, :created_at, :check_after_at,
             'pending', NULL, :related_plan_id)
        RETURNING id, user_id, strategy, hypothesis, created_at,
                  check_after_at, outcome, measured_at, related_plan_id
        """,
        {
            "user_id": user_id,
            "strategy": strategy,
            "hypothesis": hypothesis,
            "created_at": created_at,
            "check_after_at": check_after_at,
            "related_plan_id": related_plan_id,
        },
    )
    assert row is not None
    return row


def get_interventions(user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    return _fetch_all(
        f"""
        SELECT id, user_id, strategy, hypothesis, created_at, check_after_at,
               outcome, measured_at, related_plan_id
        FROM {AGENT_INTERVENTIONS}
        WHERE user_id = :user_id
        ORDER BY created_at DESC, id DESC
        LIMIT :limit
        """,
        {"user_id": user_id, "limit": limit},
    )


def list_due_interventions(
    as_of: date, limit: int = 200
) -> list[dict[str, Any]]:
    """Backend measurement job: pending interventions whose check date passed."""
    return _fetch_all(
        f"""
        SELECT id, user_id, strategy, hypothesis, created_at, check_after_at,
               outcome, measured_at, related_plan_id
        FROM {AGENT_INTERVENTIONS}
        WHERE outcome = 'pending'
          AND check_after_at IS NOT NULL
          AND (check_after_at AT TIME ZONE 'UTC')::date <= :as_of
        ORDER BY check_after_at ASC, id ASC
        LIMIT :limit
        """,
        {"as_of": as_of, "limit": limit},
    )


def update_intervention_outcome(
    intervention_id: int, outcome: str, measured_at: datetime
) -> None:
    _execute(
        f"""
        UPDATE {AGENT_INTERVENTIONS}
        SET outcome = :outcome, measured_at = :measured_at
        WHERE id = :intervention_id
        """,
        {
            "intervention_id": intervention_id,
            "outcome": outcome,
            "measured_at": measured_at,
        },
    )


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------


def get_recent_notifications(
    user_id: int, limit: int = 10
) -> list[dict[str, Any]]:
    return _fetch_all(
        f"""
        SELECT id, message, cta, cta_target_id, status, created_at
        FROM {NOTIFICATIONS}
        WHERE user_id = :user_id
        ORDER BY created_at DESC, id DESC
        LIMIT :limit
        """,
        {"user_id": user_id, "limit": limit},
    )


def has_notification_since(
    user_id: int, cutoff: datetime, run_at: datetime
) -> bool:
    """True when a notification exists with cutoff < created_at <= run_at."""
    row = _fetch_one(
        f"""
        SELECT 1 AS found
        FROM {NOTIFICATIONS}
        WHERE user_id = :user_id
          AND created_at > :cutoff
          AND created_at <= :run_at
        LIMIT 1
        """,
        {"user_id": user_id, "cutoff": cutoff, "run_at": run_at},
    )
    return row is not None


def insert_notification(
    *,
    user_id: int,
    message: str,
    agent_log_id: int,
    cta: str,
    cta_target_id: int | None,
    created_at: datetime,
) -> int:
    row = _execute(
        f"""
        INSERT INTO {NOTIFICATIONS}
            (user_id, message, agent_log_id, cta, cta_target_id,
             status, created_at)
        VALUES
            (:user_id, :message, :agent_log_id, :cta, :cta_target_id,
             'sent', :created_at)
        RETURNING id
        """,
        {
            "user_id": user_id,
            "message": message,
            "agent_log_id": agent_log_id,
            "cta": cta,
            "cta_target_id": cta_target_id,
            "created_at": created_at,
        },
    )
    assert row is not None
    return int(row["id"])


# ---------------------------------------------------------------------------
# Agent logs
# ---------------------------------------------------------------------------


def create_agent_log(
    *,
    user_id: int,
    signals: Any = None,
    trace: Any = None,
    created_at: datetime | None = None,
    action_taken: str = "none",
    message_sent: str | None = None,
    run_status: str = "success",
) -> int:
    row = _execute(
        f"""
        INSERT INTO {AGENT_LOGS}
            (user_id, message_sent, action_taken, created_at, signals,
             trace, run_status)
        VALUES
            (:user_id, :message_sent, :action_taken, :created_at,
             CAST(:signals AS jsonb), CAST(:trace AS jsonb), :run_status)
        RETURNING id
        """,
        {
            "user_id": user_id,
            "message_sent": message_sent,
            "action_taken": action_taken,
            "created_at": created_at or _utcnow(),
            "signals": _jsonb(signals, default=[]),
            "trace": _jsonb(trace),
            "run_status": run_status,
        },
    )
    assert row is not None
    return int(row["id"])


def update_agent_log(
    log_id: int,
    *,
    run_status: str | None = None,
    action_taken: str | None = None,
    message_sent: str | None = None,
    signals: Any = None,
    trace: Any = None,
) -> None:
    """Update only the fields passed (None means leave unchanged)."""
    sets: list[str] = []
    params: dict[str, Any] = {"id": log_id}
    if run_status is not None:
        sets.append("run_status = :run_status")
        params["run_status"] = run_status
    if action_taken is not None:
        sets.append("action_taken = :action_taken")
        params["action_taken"] = action_taken
    if message_sent is not None:
        sets.append("message_sent = :message_sent")
        params["message_sent"] = message_sent
    if signals is not None:
        sets.append("signals = CAST(:signals AS jsonb)")
        params["signals"] = _jsonb(signals)
    if trace is not None:
        sets.append("trace = CAST(:trace AS jsonb)")
        params["trace"] = _jsonb(trace)
    if not sets:
        return
    _execute(
        f"UPDATE {AGENT_LOGS} SET {', '.join(sets)} WHERE id = :id",
        params,
    )


def attach_message_to_log(log_id: int, message: str) -> None:
    """Record a sent notification on its agent log."""
    _execute(
        f"""
        UPDATE {AGENT_LOGS}
        SET message_sent = :message, action_taken = 'nudge'
        WHERE id = :id
        """,
        {"id": log_id, "message": message},
    )