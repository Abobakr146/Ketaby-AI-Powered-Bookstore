"""LangChain tools for the Reading Coach.

Every tool:
- is built per run through build_tools(RunContext), so user_id / as_of /
  agent_log_id are never LLM-visible arguments;
- returns a small JSON string (errors as {"error": "..."});
- never raises to the LLM.

Calendar tools (get_free_slots, propose_calendar_event) are intentionally
not exposed yet.
"""

from __future__ import annotations

import calendar
import json
import logging
import math
import random
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, get_args

from langchain_core.tools import BaseTool, tool

from ai_features.schemas.coach import NotificationCTA

from . import compute, db

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Server-side caps (move to config.py if the team centralizes config there)
# ---------------------------------------------------------------------------
MAX_NOTIFICATION_WORDS = 60
MAX_NOTIFICATION_CHARS = 600
MAX_PAST_NOTIFICATIONS = 10
MAX_UNFINISHED_BOOKS = 20
MAX_BOOK_LIST = 20
MAX_SESSIONS_RETURNED = 30
MAX_RECOMMENDATIONS = 10
MAX_RECAP_CHUNKS = 500
MAX_RECAP_CHARS = 3500
MAX_RECAP_PAGE = 10000
MAX_PLAN_DURATION_DAYS = 60
MAX_DAILY_PAGES_TARGET = 200
MAX_MONTHLY_GOAL = 100
MAX_CHECK_AFTER_DAYS = 30
MAX_PLANS_PER_RUN = 2
MAX_INTERVENTIONS_PER_RUN = 3
MAX_PAGES_LEFT = 100_000
MAX_PACE_DAYS = 3650
MAX_PAGES_PER_DAY = 10_000

ALLOWED_CTAS = frozenset(get_args(NotificationCTA))
_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Run context (injected by agent.py)
# ---------------------------------------------------------------------------


@dataclass
class RunContext:
    user_id: int
    as_of: date
    agent_log_id: int | None = None  # agent.py should create the log first

    @property
    def run_at(self) -> datetime:
        """Reproducible UTC timestamp for writes (start of as_of day)."""
        return datetime.combine(self.as_of, time.min, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# JSON helpers
# ---------------------------------------------------------------------------


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (set, tuple)):
        return list(value)
    return str(value)


def _json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, default=_json_default)


def _merge_sessions(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[Any, dict[str, Any]] = {}
    for group in groups:
        for session in group:
            key = session.get("id")
            if key is None:
                key = (
                    session.get("book_id"),
                    session.get("session_date"),
                    session.get("pages_read"),
                    session.get("duration_minutes"),
                )
            merged[key] = session
    return list(merged.values())


def _norm_title(value: Any) -> str:
    return " ".join(str(value or "").lower().split())


# ---------------------------------------------------------------------------
# Existing module adapters
# ---------------------------------------------------------------------------


def _recommendation_payload(user_id: int, as_of: date, limit: int) -> dict[str, Any]:
    """Lazy-call the existing recommendation engine (raises on failure)."""
    rec_root = Path(__file__).resolve().parents[2] / "recommendation_system"
    if str(rec_root) not in sys.path:
        sys.path.insert(0, str(rec_root))

    from config.recommendation_config import RecommendationConfig  # type: ignore
    from recommendation_engine import generate_recommendations  # type: ignore

    from ai_features.db.loaders import load_books_from_db, load_reader_data

    user, states, interactions = load_reader_data(
        str(user_id), include_embeddings=True
    )
    books = load_books_from_db(include_embeddings=True)
    states_by_book = {state.book_id: state for state in states}
    interacted = {
        item.book_id: books[item.book_id]
        for item in interactions
        if item.book_id in books
    }
    result = generate_recommendations(
        user=user,
        user_interactions=interactions,
        interacted_books=interacted,
        catalog_books=list(books.values()),
        user_book_states=states_by_book,
        config=RecommendationConfig(),
        limit=limit,
        rng=random.Random(f"{user_id}:{as_of.isoformat()}"),
    )
    recommendations = []
    for item in result.items:
        book = books.get(item.book_id)
        recommendations.append(
            {
                "book_id": _maybe_int(item.book_id),
                "title": book.title if book else None,
                "authors": list(book.authors) if book else [],
                "rank": item.rank,
                "source": item.source,
            }
        )
    return {
        "recommendations": recommendations,
        "algorithm_version": result.algorithm_version,
    }


def _maybe_int(value: Any) -> Any:
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


def _recap_source(book_id: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Chapters + chunks through the retrieval layer, with a SQL fallback."""
    try:
        from ai_features.book_assistant_chatbot.retrieval import (
            database as retrieval_db,
        )

        chapters = retrieval_db.fetch_chapters(str(book_id))
        chunks = retrieval_db.fetch_chunks(str(book_id), MAX_RECAP_CHUNKS)
        if chapters or chunks:
            return chapters or [], chunks or []
    except Exception:
        logger.info("retrieval layer unavailable for recap; using SQL fallback")

    chapters = db._fetch_all(  # same tables as the retrieval layer
        """
        SELECT chapter_title, chapter_level, chapter_page_number
        FROM public.book_chapter_titles
        WHERE book_id = :book_id
        ORDER BY chapter_page_number NULLS LAST, chapter_title
        """,
        {"book_id": book_id},
    )
    chunks = db._fetch_all(
        """
        SELECT vector_id::text AS vector_id, chunk_title, chunk_text
        FROM vector_schema.book_vectors
        WHERE book_id = :book_id
        ORDER BY vector_id
        LIMIT :limit
        """,
        {"book_id": book_id, "limit": MAX_RECAP_CHUNKS},
    )
    return chapters, chunks


def _recap_payload(
    book: dict[str, Any],
    page: int,
    chapters: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    total_pages = int(book.get("total_pages") or 0)
    ordered_chapters = sorted(
        chapters,
        key=lambda c: (
            c.get("chapter_page_number") is None,
            c.get("chapter_page_number") or 0,
            str(c.get("chapter_title") or ""),
        ),
    )
    included = [
        c
        for c in ordered_chapters
        if c.get("chapter_page_number") is not None
        and int(c["chapter_page_number"]) <= page
    ]
    allowed = {_norm_title(c.get("chapter_title")) for c in included} - {""}

    selected: list[dict[str, Any]] = []
    for chunk in chunks:
        ct = _norm_title(chunk.get("chunk_title"))
        if not ct:
            continue
        if any(ct == t or ct.startswith(t) or t in ct or ct in t for t in allowed):
            selected.append(chunk)

    if not selected and chunks:
        # No title match: approximate reading order by chunk position.
        if total_pages > 0:
            take = max(1, math.ceil(len(chunks) * min(page, total_pages) / total_pages))
        else:
            take = min(len(chunks), 10)
        selected = list(chunks)[:take]

    parts: list[str] = []
    total_chars = 0
    truncated = False
    for chunk in selected:
        text = str(chunk.get("chunk_text") or "").strip()
        if not text:
            continue
        title = str(chunk.get("chunk_title") or "").strip()
        block = f"[{title}]\n{text}" if title else text
        if total_chars + len(block) + 2 > MAX_RECAP_CHARS:
            remaining = MAX_RECAP_CHARS - total_chars
            if remaining > 80:
                parts.append(block[:remaining])
            truncated = True
            break
        parts.append(block)
        total_chars += len(block) + 2

    if not parts:
        raise LookupError("no recap chunks found")

    return {
        "book_id": book.get("book_id"),
        "title": book.get("title"),
        "authors": list(book.get("authors") or []),
        "up_to_page": page,
        "total_pages": total_pages,
        "chapters_included": [
            {
                "chapter_title": c.get("chapter_title"),
                "chapter_page_number": c.get("chapter_page_number"),
            }
            for c in included
        ],
        "recap": "\n\n".join(parts),
        "truncated": truncated,
    }


# ---------------------------------------------------------------------------
# Tool factory
# ---------------------------------------------------------------------------


def build_tools(ctx: RunContext) -> list[BaseTool]:
    state = {"plans_created": 0, "interventions_logged": 0}

    # ------------------------------- READ ---------------------------------

    @tool
    def get_unfinished_books() -> str:
        """Returns the reader's purchased unfinished books with book_id, title, authors, total_pages, current_page, progress_pct, pages_left, last_read_at, days_since_last_read, days_since_purchase_not_started, and active_books_count (books at 5-80% progress)."""
        try:
            rows = db.get_unfinished_books(ctx.user_id, limit=100)
            active_count = compute.active_books_count(rows)
            books = []
            for row in rows[:MAX_UNFINISHED_BOOKS]:
                metrics = compute.book_progress_metrics(row, ctx.as_of)
                books.append(
                    {
                        "book_id": row.get("book_id"),
                        "title": row.get("title"),
                        "authors": list(row.get("authors") or []),
                        "total_pages": row.get("total_pages"),
                        "current_page": row.get("current_page"),
                        "progress_pct": metrics["progress_pct"],
                        "pages_left": metrics["pages_left"],
                        "last_read_at": metrics["last_read_at"],
                        "days_since_last_read": metrics["days_since_last_read"],
                        "days_since_purchase_not_started": compute.days_since_purchase_not_started(
                            row, ctx.as_of
                        ),
                        "active": metrics["active"],
                    }
                )
            return _json(
                {
                    "as_of": ctx.as_of,
                    "active_books_count": active_count,
                    "unfinished_books": books,
                }
            )
        except Exception:
            logger.exception("get_unfinished_books failed")
            return _json({"error": "unfinished_books_unavailable"})

    @tool
    def get_recent_reading_sessions(days: int = 21) -> str:
        """Returns reading sessions from the last `days` days (capped at 90) with date, pages, duration, plus metrics: days_since_last_read, sessions_last_7d, avg_sessions_per_week_prev_3w, avg_pages_per_session_30d, median_pages_per_session_30d, avg_pages_last_3_sessions, pages_per_day_30d."""
        try:
            window_days = max(1, min(int(days), 90))
            sessions_30d = db.get_reading_sessions(
                ctx.user_id, ctx.as_of - timedelta(days=29), ctx.as_of
            )
            last_three = db.get_last_reading_sessions(ctx.user_id, 3, ctx.as_of)
            metrics = compute.reading_activity_metrics(
                _merge_sessions(sessions_30d, last_three), ctx.as_of
            )
            state_days = compute.days_since_last_read(
                db.get_latest_last_read_at(ctx.user_id), ctx.as_of
            )
            candidates = [
                d
                for d in (metrics.get("days_since_last_read"), state_days)
                if d is not None
            ]
            metrics["days_since_last_read"] = min(candidates) if candidates else None

            window = db.get_reading_sessions(
                ctx.user_id,
                ctx.as_of - timedelta(days=window_days - 1),
                ctx.as_of,
            )
            ordered = sorted(
                window,
                key=lambda s: (
                    s.get("session_date") or date.min,
                    s.get("id") or 0,
                ),
                reverse=True,
            )
            sessions = [
                {
                    "session_date": s.get("session_date"),
                    "book_id": s.get("book_id"),
                    "pages_read": s.get("pages_read"),
                    "duration_minutes": s.get("duration_minutes"),
                }
                for s in ordered[:MAX_SESSIONS_RETURNED]
            ]
            return _json(
                {
                    "as_of": ctx.as_of,
                    "window_days": window_days,
                    "session_count_in_window": len(window),
                    "sessions": sessions,
                    "metrics": metrics,
                }
            )
        except Exception:
            logger.exception("get_recent_reading_sessions failed")
            return _json({"error": "reading_sessions_unavailable"})

    @tool
    def get_goal_status() -> str:
        """Returns the reader's monthly_books_goal, finished_this_month, books_left_to_goal, days_left_in_month, and goal_updated_at."""
        try:
            profile = db.get_user_profile(ctx.user_id)
            if profile is None:
                return _json({"error": "user_not_found"})
            month_start = ctx.as_of.replace(day=1)
            last_day = calendar.monthrange(ctx.as_of.year, ctx.as_of.month)[1]
            month_end = date(ctx.as_of.year, ctx.as_of.month, last_day)
            completed = db.get_completed_books_in_range(
                ctx.user_id, month_start, month_end
            )
            finished = compute.finished_this_month(completed, ctx.as_of)
            goal = profile.get("monthly_books_goal")
            left = (
                max(int(goal) - finished, 0)
                if goal is not None
                else None
            )
            return _json(
                {
                    "as_of": ctx.as_of,
                    "monthly_books_goal": goal,
                    "finished_this_month": finished,
                    "books_left_to_goal": left,
                    "days_left_in_month": compute.days_left_in_month(ctx.as_of),
                    "goal_updated_at": profile.get("goal_updated_at"),
                }
            )
        except Exception:
            logger.exception("get_goal_status failed")
            return _json({"error": "goal_status_unavailable"})

    @tool
    def get_case_file() -> str:
        """Returns recent interventions (strategy, hypothesis, outcome, check_after_at, measured_at, related_plan_id), plus attempts and failed (no_change/worse) outcome counts per strategy over the last 14 days, including interventions not linked to a plan."""
        try:
            interventions = db.get_interventions(ctx.user_id, limit=50)
            attempts = compute.strategy_attempt_counts(interventions, ctx.as_of, 14)
            failed = compute.failed_strategy_counts(interventions, ctx.as_of, 14)
            repeated = [
                {
                    "strategy": strategy,
                    "failed_last_14d": failed_count,
                    "attempts_last_14d": attempts.get(strategy, 0),
                }
                for strategy, failed_count in sorted(
                    failed.items(), key=lambda item: (-item[1], item[0])
                )
            ]
            return _json(
                {
                    "as_of": ctx.as_of,
                    "interventions": interventions,
                    "attempts_last_14d_by_strategy": attempts,
                    "failed_last_14d_by_strategy": failed,
                    "repeated_failed_strategies": repeated,
                }
            )
        except Exception:
            logger.exception("get_case_file failed")
            return _json({"error": "case_file_unavailable"})

    @tool
    def get_past_notifications() -> str:
        """Returns the reader's recent notifications (message, cta, cta_target_id, status, created_at), newest first."""
        try:
            rows = db.get_recent_notifications(
                ctx.user_id, limit=MAX_PAST_NOTIFICATIONS
            )
            return _json({"notifications": rows})
        except Exception:
            logger.exception("get_past_notifications failed")
            return _json({"error": "notifications_unavailable"})

    @tool
    def get_wishlist() -> str:
        """Returns books on the reader's wishlist with book_id, title, authors, and total_pages."""
        try:
            rows = db.get_wishlist(ctx.user_id, limit=MAX_BOOK_LIST)
            return _json({"wishlist": rows})
        except Exception:
            logger.exception("get_wishlist failed")
            return _json({"error": "wishlist_unavailable"})

    @tool
    def get_cart() -> str:
        """Returns books in the reader's cart with book_id, title, authors, and total_pages."""
        try:
            rows = db.get_cart(ctx.user_id, limit=MAX_BOOK_LIST)
            return _json({"cart": rows})
        except Exception:
            logger.exception("get_cart failed")
            return _json({"error": "cart_unavailable"})

    @tool
    def get_next_book_recommendations(limit: int = 5) -> str:
        """Returns ranked next-book recommendations (book_id, title, authors, rank, source) from the Ketaby recommendation engine; at most 10 books."""
        try:
            n = max(1, min(int(limit), MAX_RECOMMENDATIONS))
            return _json(_recommendation_payload(ctx.user_id, ctx.as_of, n))
        except Exception:
            logger.exception("get_next_book_recommendations failed")
            return _json({"error": "recommendations_unavailable"})

    @tool
    def get_book_recap(book_id: int, up_to_page: int) -> str:
        """Returns the book title/authors, chapters included, and text passages from the book up to `up_to_page` (length-capped) for recapping what the reader has read so far."""
        try:
            book = db.get_book(int(book_id))
            if book is None:
                return _json({"error": "book_not_found"})
            total = int(book.get("total_pages") or 0)
            page = max(1, int(up_to_page))
            if total > 0:
                page = min(page, total)
            page = min(page, MAX_RECAP_PAGE)
            chapters, chunks = _recap_source(int(book_id))
            return _json(_recap_payload(book, page, chapters, chunks))
        except Exception:
            logger.exception("get_book_recap failed")
            return _json({"error": "recap_unavailable"})

    # ------------------------------ COMPUTE -------------------------------

    @tool
    def calc_required_pace(
        pages_left: int,
        days_left: int,
        historical_pages_per_day: float | None = None,
    ) -> str:
        """Returns required_pages_per_day to finish `pages_left` in `days_left` days, the pace used (supplied historical_pages_per_day or the reader's actual last-30-day pace when omitted), projected_pages, pages_shortfall, achievable, and days_needed_at_historical."""
        try:
            if pages_left < 0:
                return _json({"error": "invalid_pages_left"})
            if days_left < 1:
                return _json({"error": "invalid_days_left"})
            pages = min(int(pages_left), MAX_PAGES_LEFT)
            days = min(int(days_left), MAX_PACE_DAYS)

            sessions = db.get_reading_sessions(
                ctx.user_id, ctx.as_of - timedelta(days=29), ctx.as_of
            )
            actual = compute.pages_per_day_30d(sessions, ctx.as_of)
            if historical_pages_per_day is None:
                pace = actual
            else:
                pace = float(historical_pages_per_day)
                if not math.isfinite(pace) or pace < 0:
                    return _json({"error": "invalid_historical_pages_per_day"})
                pace = min(pace, MAX_PAGES_PER_DAY)

            required = compute.required_pace(pages, days) or 0.0
            projected = pace * days
            shortfall = max(float(pages) - projected, 0.0)
            if pages == 0:
                days_needed = 0
            elif pace > 0:
                days_needed = math.ceil(pages / pace)
            else:
                days_needed = None
            return _json(
                {
                    "pages_left": pages,
                    "days_left": days,
                    "required_pages_per_day": round(required, 2),
                    "historical_pages_per_day_used": round(pace, 2),
                    "reader_actual_pages_per_day_30d": round(actual, 2),
                    "projected_pages": round(projected, 2),
                    "pages_shortfall": round(shortfall, 2),
                    "achievable": pace >= required,
                    "days_needed_at_historical": days_needed,
                }
            )
        except Exception:
            logger.exception("calc_required_pace failed")
            return _json({"error": "pace_calculation_unavailable"})

    # ------------------------------- WRITE --------------------------------

    @tool
    def create_reading_plan_or_quest(
        plan_type: Literal["micro_quest", "schedule", "goal_adjustment"],
        book_id: int | None = None,
        daily_pages_target: int | None = None,
        duration_days: int | None = None,
        new_monthly_goal: int | None = None,
    ) -> str:
        """Creates a PROPOSED plan or goal adjustment and returns its id and status. goal_adjustment requires new_monthly_goal (1-100) and never changes the user's goal; micro_quest/schedule require book_id, daily_pages_target (1-200), and duration_days (1-60)."""
        try:
            if state["plans_created"] >= MAX_PLANS_PER_RUN:
                return _json({"error": "plan_limit_reached"})

            if plan_type == "goal_adjustment":
                if new_monthly_goal is None or not (
                    1 <= int(new_monthly_goal) <= MAX_MONTHLY_GOAL
                ):
                    return _json({"error": "invalid_new_monthly_goal"})
                row = db.insert_plan(
                    user_id=ctx.user_id,
                    book_id=None,
                    plan_type=plan_type,
                    daily_pages_target=None,
                    duration_days=None,
                    new_monthly_goal=int(new_monthly_goal),
                    created_at=ctx.run_at,
                )
                state["plans_created"] += 1
                return _json({"status": "proposed", "plan": row})

            if plan_type not in ("micro_quest", "schedule"):
                return _json({"error": "invalid_plan_type"})
            if book_id is None or daily_pages_target is None or duration_days is None:
                return _json({"error": "missing_plan_fields"})
            if new_monthly_goal is not None:
                return _json({"error": "new_monthly_goal_only_for_goal_adjustment"})
            target = int(daily_pages_target)
            days = int(duration_days)
            if not (1 <= target <= MAX_DAILY_PAGES_TARGET):
                return _json({"error": "invalid_daily_pages_target"})
            if not (1 <= days <= MAX_PLAN_DURATION_DAYS):
                return _json({"error": "invalid_duration_days"})

            book_state = db.get_book_state(ctx.user_id, int(book_id))
            if book_state is None or not book_state.get("purchased"):
                return _json({"error": "book_not_purchased"})
            total = int(book_state.get("total_pages") or 0)
            current = int(book_state.get("current_page") or 0)
            if book_state.get("completed") or book_state.get("completed_at") is not None or (
                total > 0 and current >= total
            ):
                return _json({"error": "book_already_completed"})

            row = db.insert_plan(
                user_id=ctx.user_id,
                book_id=int(book_id),
                plan_type=plan_type,
                daily_pages_target=target,
                duration_days=days,
                new_monthly_goal=None,
                created_at=ctx.run_at,
            )
            state["plans_created"] += 1
            return _json(
                {
                    "status": "proposed",
                    "plan": row,
                    "book_title": book_state.get("title"),
                }
            )
        except Exception:
            logger.exception("create_reading_plan_or_quest failed")
            return _json({"error": "plan_unavailable"})

    @tool
    def log_intervention(
        strategy: str,
        hypothesis: str,
        check_after_days: int = 7,
        related_plan_id: int | None = None,
    ) -> str:
        """Records a chosen intervention approach and returns the saved intervention with its check date. Requires strategy, hypothesis, and check_after_days (1-30); optional related_plan_id must belong to this reader."""
        try:
            if state["interventions_logged"] >= MAX_INTERVENTIONS_PER_RUN:
                return _json({"error": "intervention_limit_reached"})
            raw = str(strategy or "").strip().lower()
            norm = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")[:64]
            if not norm:
                return _json({"error": "invalid_strategy"})
            hyp = str(hypothesis or "").strip()
            if not hyp:
                return _json({"error": "invalid_hypothesis"})
            if len(hyp) > 500:
                return _json({"error": "hypothesis_too_long"})
            days = int(check_after_days)
            if not (1 <= days <= MAX_CHECK_AFTER_DAYS):
                return _json({"error": "invalid_check_after_days"})

            plan_id: int | None = None
            if related_plan_id is not None:
                plan_id = int(related_plan_id)
                if db.get_plan(ctx.user_id, plan_id) is None:
                    return _json({"error": "plan_not_found"})

            created_at = ctx.run_at
            row = db.insert_intervention(
                user_id=ctx.user_id,
                strategy=norm,
                hypothesis=hyp,
                created_at=created_at,
                check_after_at=created_at + timedelta(days=days),
                related_plan_id=plan_id,
            )
            state["interventions_logged"] += 1
            return _json({"status": "logged", "intervention": row})
        except Exception:
            logger.exception("log_intervention failed")
            return _json({"error": "intervention_unavailable"})

    @tool
    def send_user_notification(
        message: str,
        cta: str,
        cta_target_id: int | None = None,
    ) -> str:
        """Sends ONE notification with ONE call to action and returns {'status':'sent'|'blocked','reason':...}. message must be 1-60 words with no URLs. cta is one of open_book, review_plan, open_goal, view_recommendations, open_cart, open_wishlist. open_book requires a book_id target, review_plan requires a plan_id target, and other CTAs require no target. At most one notification per reader in a rolling 24 hours."""
        try:
            run_at = ctx.run_at
            if db.has_notification_since(
                ctx.user_id, run_at - timedelta(hours=24), run_at
            ):
                return _json({"status": "blocked", "reason": "notification_rate_limited"})

            text = str(message or "").strip()
            if not text:
                return _json({"status": "blocked", "reason": "empty_message"})
            if len(text.split()) > MAX_NOTIFICATION_WORDS:
                return _json({"status": "blocked", "reason": "message_too_long"})
            if len(text) > MAX_NOTIFICATION_CHARS:
                return _json({"status": "blocked", "reason": "message_too_long"})
            if _URL_RE.search(text):
                return _json(
                    {"status": "blocked", "reason": "message_must_not_contain_links"}
                )

            cta_value = str(cta or "").strip()
            if cta_value not in ALLOWED_CTAS:
                return _json({"status": "blocked", "reason": "invalid_cta"})

            target: int | None = None
            if cta_value == "open_book":
                if cta_target_id is None:
                    return _json({"status": "blocked", "reason": "invalid_cta_target"})
                target = int(cta_target_id)
                if db.get_book(target) is None:
                    return _json({"status": "blocked", "reason": "invalid_cta_target"})
            elif cta_value == "review_plan":
                if cta_target_id is None:
                    return _json({"status": "blocked", "reason": "invalid_cta_target"})
                target = int(cta_target_id)
                plan = db.get_plan(ctx.user_id, target)
                if plan is None or plan.get("status") not in ("proposed", "active"):
                    return _json({"status": "blocked", "reason": "invalid_cta_target"})
            elif cta_target_id is not None:
                return _json(
                    {"status": "blocked", "reason": "cta_target_not_allowed"}
                )

            log_id = ctx.agent_log_id
            if log_id is None:
                # Safety net; agent.py should create the log before the graph runs.
                log_id = db.create_agent_log(
                    user_id=ctx.user_id,
                    signals=[],
                    created_at=run_at,
                    action_taken="none",
                )
                ctx.agent_log_id = log_id

            notification_id = db.insert_notification(
                user_id=ctx.user_id,
                message=text,
                agent_log_id=log_id,
                cta=cta_value,
                cta_target_id=target,
                created_at=run_at,
            )
            db.attach_message_to_log(log_id, text)
            return _json(
                {"status": "sent", "reason": "ok", "notification_id": notification_id}
            )
        except Exception:
            logger.exception("send_user_notification failed")
            return _json({"error": "notification_unavailable"})

    return [
        get_unfinished_books,
        get_recent_reading_sessions,
        get_goal_status,
        get_case_file,
        get_past_notifications,
        get_wishlist,
        get_cart,
        get_next_book_recommendations,
        get_book_recap,
        calc_required_pace,
        create_reading_plan_or_quest,
        log_intervention,
        send_user_notification,
    ]