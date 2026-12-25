"""Central metric calculations for the Reading Coach.

Design rules:
- Pure functions: no DB, no LLM, no clock reads. `as_of` is always injected.
- Signals (signals.py) and agent tools both import from here.
- Window conventions (all dates inclusive, UTC):
    * last N days           -> [as_of - (N-1), as_of]
    * last 7 days           -> [as_of - 6,  as_of]
    * previous 3 weeks      -> [as_of - 27, as_of - 7]  (21 days before last 7)
    * last 30 days          -> [as_of - 29, as_of]
- Sessions after `as_of` are ignored.
- Averages/medians return None when the window has no sessions.
- Convenience summaries returned to tools round display values only; raw
  metric functions are the source of truth for signals.
"""

from __future__ import annotations

import calendar
import statistics
from datetime import date, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Any, Iterable, Mapping, Sequence

if TYPE_CHECKING:  # avoid importing schemas at runtime
    from ai_features.schemas.coach import InterventionOutcome

# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

Session = Mapping[str, Any]
Book = Mapping[str, Any]


def _as_utc_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime.combine(value, time.min)
    elif isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            try:
                dt = datetime.combine(date.fromisoformat(value[:10]), time.min)
            except ValueError:
                return None
    else:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        dt = _as_utc_datetime(value)
        return dt.date() if dt else None
    return None


def _session_date(session: Session) -> date | None:
    return _as_date(session.get("session_date") or session.get("date"))


def _session_pages(session: Session) -> float:
    try:
        return float(session.get("pages_read") or 0)
    except (TypeError, ValueError):
        return 0.0


def _sessions_between(
    sessions: Iterable[Session], start: date, end: date
) -> list[Session]:
    selected: list[Session] = []
    for session in sessions:
        day = _session_date(session)
        if day is not None and start <= day <= end:
            selected.append(session)
    return selected


def _up_to_as_of(sessions: Iterable[Session], as_of: date) -> list[Session]:
    return [s for s in sessions if (d := _session_date(s)) is not None and d <= as_of]


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(float(value), digits)


# ---------------------------------------------------------------------------
# 2.1 Reading activity
# ---------------------------------------------------------------------------


def days_since_last_read(last_read_at: Any, as_of: date) -> int | None:
    """Days since the latest reading activity, or None if never read."""
    day = _as_date(last_read_at)
    if day is None:
        return None
    return max(0, (as_of - day).days)


def sessions_last_7d(sessions: Iterable[Session], as_of: date) -> int:
    """Number of reading sessions in the last 7 days (inclusive of as_of)."""
    return len(_sessions_between(sessions, as_of - timedelta(days=6), as_of))


def avg_sessions_per_week_prev_3w(
    sessions: Iterable[Session], as_of: date
) -> float:
    """Average weekly sessions over the 3 weeks before the last 7 days."""
    window = _sessions_between(
        sessions, as_of - timedelta(days=27), as_of - timedelta(days=7)
    )
    return round(len(window) / 3.0, 2)


def avg_pages_per_session_30d(
    sessions: Iterable[Session], as_of: date
) -> float | None:
    window = _sessions_between(sessions, as_of - timedelta(days=29), as_of)
    if not window:
        return None
    return sum(_session_pages(s) for s in window) / len(window)


def median_pages_per_session_30d(
    sessions: Iterable[Session], as_of: date
) -> float | None:
    window = _sessions_between(sessions, as_of - timedelta(days=29), as_of)
    if not window:
        return None
    return float(statistics.median(_session_pages(s) for s in window))


def avg_pages_last_3_sessions(
    sessions: Iterable[Session], as_of: date
) -> float | None:
    eligible = _up_to_as_of(sessions, as_of)
    if not eligible:
        return None
    ordered = sorted(
        eligible,
        key=lambda s: (
            _session_date(s) or date.min,
            int(s.get("id") or 0),
        ),
    )
    last_three = ordered[-3:]
    return sum(_session_pages(s) for s in last_three) / len(last_three)


def pages_per_day_30d(sessions: Iterable[Session], as_of: date) -> float:
    """Average daily pages over the fixed 30-day window (total / 30)."""
    window = _sessions_between(sessions, as_of - timedelta(days=29), as_of)
    return sum(_session_pages(s) for s in window) / 30.0


def reading_activity_metrics(
    sessions: Sequence[Session], as_of: date
) -> dict[str, Any]:
    """Display summary used by get_recent_reading_sessions.

    `sessions` should include at least the last 30 days plus the user's last
    3 sessions so avg_pages_last_3_sessions is accurate.
    """
    latest = max(
        (
            d
            for s in _up_to_as_of(sessions, as_of)
            if (d := _session_date(s)) is not None
        ),
        default=None,
    )
    return {
        "days_since_last_read": days_since_last_read(latest, as_of),
        "sessions_last_7d": sessions_last_7d(sessions, as_of),
        "avg_sessions_per_week_prev_3w": avg_sessions_per_week_prev_3w(
            sessions, as_of
        ),
        "avg_pages_per_session_30d": _round(
            avg_pages_per_session_30d(sessions, as_of)
        ),
        "median_pages_per_session_30d": _round(
            median_pages_per_session_30d(sessions, as_of)
        ),
        "avg_pages_last_3_sessions": _round(
            avg_pages_last_3_sessions(sessions, as_of)
        ),
        "pages_per_day_30d": _round(pages_per_day_30d(sessions, as_of)),
    }


# ---------------------------------------------------------------------------
# 2.2 Book progress
# ---------------------------------------------------------------------------


def progress_pct(current_page: Any, total_pages: Any) -> float:
    """Reading progress percentage in [0, 100]. 0 when page count is unknown."""
    try:
        total = int(total_pages or 0)
        current = int(current_page or 0)
    except (TypeError, ValueError):
        return 0.0
    if total <= 0:
        return 0.0
    current = min(max(current, 0), total)
    return (current / total) * 100.0


def pages_left(current_page: Any, total_pages: Any) -> int:
    try:
        total = max(int(total_pages or 0), 0)
        current = min(max(int(current_page or 0), 0), total)
    except (TypeError, ValueError):
        return 0
    return max(total - current, 0)


def active_books_count(books: Iterable[Book]) -> int:
    """Books whose progress is between 5% and 80% inclusive."""
    count = 0
    for book in books:
        pct = progress_pct(book.get("current_page"), book.get("total_pages"))
        if 5.0 <= pct <= 80.0:
            count += 1
    return count


def last_read_at(book: Book) -> Any:
    """Return the stored last-read timestamp for a book (or None)."""
    return book.get("last_read_at")


def book_progress_metrics(book: Book, as_of: date) -> dict[str, Any]:
    """Display summary used by get_unfinished_books."""
    pct = progress_pct(book.get("current_page"), book.get("total_pages"))
    return {
        "progress_pct": round(pct, 1),
        "pages_left": pages_left(book.get("current_page"), book.get("total_pages")),
        "active": 5.0 <= pct <= 80.0,
        "last_read_at": book.get("last_read_at"),
        "days_since_last_read": days_since_last_read(
            book.get("last_read_at"), as_of
        ),
    }


# ---------------------------------------------------------------------------
# 2.3 Monthly goal
# ---------------------------------------------------------------------------


def finished_this_month(books: Iterable[Book], as_of: date) -> int:
    """Books with completed_at inside as_of's calendar month."""
    count = 0
    for book in books:
        completed = _as_date(book.get("completed_at"))
        if (
            completed is not None
            and completed.year == as_of.year
            and completed.month == as_of.month
        ):
            count += 1
    return count


def days_left_in_month(as_of: date) -> int:
    """Days from as_of through the end of its month, inclusive."""
    last_day = calendar.monthrange(as_of.year, as_of.month)[1]
    return last_day - as_of.day + 1


def required_pace(pages_left: Any, days_left: Any) -> float | None:
    """Pages per day needed to finish the remaining pages."""
    try:
        remaining = float(pages_left or 0)
        days = int(days_left or 0)
    except (TypeError, ValueError):
        return None
    if days <= 0:
        return None
    return max(remaining, 0.0) / days


# ---------------------------------------------------------------------------
# 2.4 Purchase activity
# ---------------------------------------------------------------------------


def _is_started(book: Book) -> bool:
    try:
        current = int(book.get("current_page") or 0)
    except (TypeError, ValueError):
        current = 0
    return current > 0 or book.get("last_read_at") is not None


def days_since_purchase_not_started(book: Book, as_of: date) -> int | None:
    """Days since purchase when a purchased book has no reading activity."""
    if not book.get("purchased_at") or _is_started(book):
        return None
    purchased_day = _as_date(book.get("purchased_at"))
    if purchased_day is None:
        return None
    return max(0, (as_of - purchased_day).days)


def max_days_since_purchase_not_started(
    books: Iterable[Book], as_of: date
) -> int | None:
    values = [
        d
        for book in books
        if (d := days_since_purchase_not_started(book, as_of)) is not None
    ]
    return max(values) if values else None


# ---------------------------------------------------------------------------
# 2.5 Intervention measurement
# ---------------------------------------------------------------------------


def intervention_windows(intervention: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return equal-length before/after windows for an intervention.

    Window length N = rounded (check_after_at - created_at) in days.
    Before: [D-N, D-1]; After: [D, D+N-1], where D = UTC date of created_at.
    Returns None when timestamps are missing/invalid or N < 1.
    """
    created = _as_utc_datetime(intervention.get("created_at"))
    check = _as_utc_datetime(intervention.get("check_after_at"))
    if created is None or check is None:
        return None
    days = int(round((check - created).total_seconds() / 86400))
    if days < 1:
        return None
    start = created.date()
    return {
        "before_start": start - timedelta(days=days),
        "before_end": start - timedelta(days=1),
        "after_start": start,
        "after_end": start + timedelta(days=days - 1),
        "window_days": days,
    }


def outcome_counts(
    intervention: Mapping[str, Any], sessions: Iterable[Session]
) -> tuple[int, int] | None:
    """(sessions before, sessions after) for the intervention's windows."""
    windows = intervention_windows(intervention)
    if windows is None:
        return None
    before = _sessions_between(
        sessions, windows["before_start"], windows["before_end"]
    )
    after = _sessions_between(
        sessions, windows["after_start"], windows["after_end"]
    )
    return len(before), len(after)


def classify_outcome(sessions_before: int, sessions_after: int) -> "InterventionOutcome":
    """More sessions = improved, fewer = worse, equal = no_change."""
    if sessions_after > sessions_before:
        return "improved"
    if sessions_after < sessions_before:
        return "worse"
    return "no_change"


def measure_outcome(
    intervention: Mapping[str, Any], sessions: Iterable[Session]
) -> "InterventionOutcome | None":
    """Backend-only: classify an intervention from the user's sessions.

    Not an LLM tool. Returns None when the intervention has no valid window.
    The caller persists the result on agent_interventions.outcome.
    """
    counts = outcome_counts(intervention, sessions)
    if counts is None:
        return None
    return classify_outcome(*counts)


def strategy_attempt_counts(
    interventions: Iterable[Mapping[str, Any]],
    as_of: date,
    lookback_days: int = 14,
) -> dict[str, int]:
    """Interventions logged per strategy in the last `lookback_days`."""
    start = as_of - timedelta(days=max(lookback_days, 1) - 1)
    counts: dict[str, int] = {}
    for item in interventions:
        created = _as_date(item.get("created_at"))
        if created is None or not (start <= created <= as_of):
            continue
        strategy = str(item.get("strategy") or "").strip() or "unknown"
        counts[strategy] = counts.get(strategy, 0) + 1
    return counts


def failed_strategy_counts(
    interventions: Iterable[Mapping[str, Any]],
    as_of: date,
    lookback_days: int = 14,
) -> dict[str, int]:
    """Failed (no_change/worse) outcomes per strategy in the last N days.

    Uses measured_at, falling back to check_after_at / created_at. Includes
    interventions not linked to a plan (related_plan_id is not required).
    """
    start = as_of - timedelta(days=max(lookback_days, 1) - 1)
    counts: dict[str, int] = {}
    for item in interventions:
        if item.get("outcome") not in ("no_change", "worse"):
            continue
        measured = _as_date(
            item.get("measured_at")
            or item.get("check_after_at")
            or item.get("created_at")
        )
        if measured is None or not (start <= measured <= as_of):
            continue
        strategy = str(item.get("strategy") or "").strip() or "unknown"
        counts[strategy] = counts.get(strategy, 0) + 1
    return counts