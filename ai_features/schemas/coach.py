"""Schemas for the Reading Coach agent (request, signals, persistence rows)."""

from __future__ import annotations
from datetime import date, datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

from ai_features.schemas.enums import PreferredLanguage

# ---------------------------------------------------------------------------
# Request / result contract
# ---------------------------------------------------------------------------

SignalType = Literal[
    "stopped_reading",
    "frequency_drop",
    "pace_below_goal",
    "too_many_unfinished",
    "near_finish",
    "book_completed",
    "purchased_not_started",
    "goal_no_activity",
]


class Signal(BaseModel):
    type: SignalType
    severity: int = Field(ge=1, le=3)
    data: dict[str, Any] = Field(default_factory=dict)  # ids only, no numbers


class CoachRequest(BaseModel):
    user_id: int
    request_date: date  # makes every run reproducible
    signals: list[Signal] = Field(default_factory=list)


class AgentResult(BaseModel):
    message: str | None = None
    reasoning: str = ""  # internal, logged, never shown


# ---------------------------------------------------------------------------
# Persistence / tool enums
# ---------------------------------------------------------------------------

PlanType = Literal["micro_quest", "schedule", "goal_adjustment"]
PlanStatus = Literal["proposed", "active", "done", "declined", "expired"]

InterventionOutcome = Literal["pending", "improved", "no_change", "worse"]

RunStatus = Literal["success", "failed", "max_iterations"]

NotificationStatus = Literal["sent", "opened", "accepted", "dismissed"]

# Single place to change if the backend uses different CTA slugs.
NotificationCTA = Literal[
    "open_book",
    "review_plan",
    "open_goal",
    "view_recommendations",
    "open_cart",
    "open_wishlist",
]

# ---------------------------------------------------------------------------
# Row models (optional typed views over db.py results)
# ---------------------------------------------------------------------------


class CoachUserProfile(BaseModel):
    user_id: int
    monthly_books_goal: int | None = None
    goal_updated_at: datetime | None = None
    preferred_language: PreferredLanguage | None = None


class ReadingSessionRecord(BaseModel):
    id: int
    user_id: int
    book_id: int
    pages_read: int = 0
    duration_minutes: int = 0
    session_date: date


class AgentPlanRecord(BaseModel):
    id: int
    user_id: int
    book_id: int | None = None
    plan_type: PlanType
    new_monthly_goal: int | None = None
    daily_pages_target: int | None = None
    duration_days: int | None = None
    status: PlanStatus
    created_at: datetime


class InterventionRecord(BaseModel):
    id: int
    user_id: int
    strategy: str
    hypothesis: str
    created_at: datetime
    check_after_at: datetime
    outcome: InterventionOutcome = "pending"
    measured_at: datetime | None = None
    related_plan_id: int | None = None


class NotificationRecord(BaseModel):
    id: int
    user_id: int
    message: str
    agent_log_id: int | None = None
    cta: NotificationCTA
    cta_target_id: int | None = None
    status: NotificationStatus
    created_at: datetime