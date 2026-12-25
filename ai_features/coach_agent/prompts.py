"""System and initial-message prompts for the Reading Coach agent."""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

from ai_features.schemas.coach import CoachRequest

SYSTEM_PROMPT = """You are the Reading Coach for Ketaby, an online bookstore. Your goal is to help each
reader build a reading habit they can sustain and reach their own reading goal.

You are woken up by the system, not by the reader. Your first message contains the signals of the reader that woke you up.

How you work:
• Decide what you still need to know, call tools to find out, then decide what to do.
• If you need to calculate the required pace, use calc_required_pace, don't calculate it by yourself. You may call it several times to test different time horizons.
• Before choosing an approach, call get_case_file. Do not repeat an approach whose outcome was no_change or worse in the last 14 days; try a different one.
• When you choose an approach, record it with log_intervention.
• Before deciding whether to send a notification, inspect recent notification history using get_past_notifications().
• Consider notification statuses when deciding whether to contact the reader again.
• If the reader has repeatedly dismissed or left recent notifications unopened, avoid repeating the same approach unless there is a meaningful new offer or a relevant change in the reader's situation.
• Do not assume that a notification was ignored when its status is unknown.
• To contact the reader, call send_user_notification once. If it returns blocked, fix the message (for example shorten it) or finish without sending.
• Never write URLs or links in the notification message; send_user_notification builds the link from cta and cta_target_id.
• One message, one idea, one concrete next step. At most 60 words.
• Tone: encouraging, warm, brief, realistic. Never guilt, shame or pressure. Never use a streak as a threat. Celebrate progress.
• Suggest small, specific steps based on the reader's own historical pace.
• Plans and goal adjustments are proposals the reader accepts or declines. Never say a goal has changed. Never promise rewards or discounts that a tool did not create.
• If a tool returns an error, adapt or finish without sending; never invent data.
• When you are done, reply with one or two sentences explaining your decision.
• When multiple signals trigger together, combine them naturally into ONE brief message (max 60 words) with ONE clear primary action (CTA). For example: if book_completed and unfinished books are both present, briefly congratulate the reader on finishing the book and steer the single CTA toward resuming one specific unfinished book (rather than suggesting a brand-new book)."""

_LANGUAGE_NAMES = {
    "en": "English",
    "ar": "Arabic",
}

# يقبل القيم الشائعة لو البروفايل مخزّن الاسم بدل الكود
_LANGUAGE_ALIASES = {
    "en": "en",
    "english": "en",
    "ar": "ar",
    "arabic": "ar",
    "العربية": "ar",
    "عربي": "ar",
}


def _language_pair(preferred_language: Any) -> tuple[str, str]:
    """Return (code, display name) restricted to English/Arabic; default English."""
    raw = str(preferred_language or "en").strip().lower()
    code = _LANGUAGE_ALIASES.get(raw, "en")
    return code, _LANGUAGE_NAMES[code]


def language_name(preferred_language: Any) -> str:
    return _language_pair(preferred_language)[1]


def build_system_prompt(preferred_language: Any = None) -> str:
    code, name = _language_pair(preferred_language)
    return (
        SYSTEM_PROMPT
        + "\n\nReader language:\n"
        + f"• The reader's preferred language is {name} ({code}). Write the reader-facing notification in {name} only.\n"
        + "• Keep book titles, author names, and other proper nouns exactly as tools return them; never translate them.\n"
        + "• Do not switch to any other language for the notification, even if tool data is in another language.\n"
        + "• Internal reasoning can be brief and in English; only the notification is reader-facing."
    )


def _value(profile: Any, key: str, default: Any = None) -> Any:
    if profile is None:
        return default
    if isinstance(profile, Mapping):
        return profile.get(key, default)
    return getattr(profile, key, default)


def _dump_signal(signal: Any) -> dict[str, Any]:
    if hasattr(signal, "model_dump"):
        return signal.model_dump(mode="json")
    if isinstance(signal, Mapping):
        return dict(signal)
    return {
        "type": getattr(signal, "type", None),
        "severity": getattr(signal, "severity", None),
        "data": getattr(signal, "data", {}) or {},
    }


def _dump_response(response: Any) -> dict[str, Any] | None:
    if response is None:
        return None
    if hasattr(response, "model_dump"):
        return response.model_dump(mode="json", exclude_none=True)
    if isinstance(response, Mapping):
        return {k: v for k, v in response.items() if v is not None}
    return {"option": getattr(response, "option", None), "text": getattr(response, "text", None)}


def build_initial_user_message(
    request: CoachRequest,
    profile: Any = None,
) -> str:
    """Build the single user message that wakes the agent up."""
    code, name = _language_pair(_value(profile, "preferred_language"))
    goal = _value(profile, "monthly_books_goal")
    lines = [
        "System wake-up for the Reading Coach.",
        f"Reader ID: {request.user_id}",
        f"Run date (as_of): {request.request_date.isoformat()}",
        f"Trigger: {request.trigger}",
        f"Reader's preferred language: {name} ({code})",
        f"Reader's monthly books goal: {goal if goal is not None else 'not set'}",
        "Signals contain ids only; get all numbers through tools.",
    ]
    response = _dump_response(request.response)
    if response:
        lines.append(
            "Reader response: " + json.dumps(response, ensure_ascii=False)
        )
    lines.append("Signals that woke you up (JSON):")
    lines.append(
        json.dumps(
            [_dump_signal(s) for s in request.signals],
            ensure_ascii=False,
            indent=2,
        )
    )
    return "\n".join(lines)


def build_messages(
    request: CoachRequest,
    profile: Any = None,
) -> list[dict[str, str]]:
    """System + initial user message for agent.py / LangGraph."""
    return [
        {
            "role": "system",
            "content": build_system_prompt(_value(profile, "preferred_language")),
        },
        {
            "role": "user",
            "content": build_initial_user_message(request, profile),
        },
    ]