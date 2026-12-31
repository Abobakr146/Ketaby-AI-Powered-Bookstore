"""Automatic review moderation powered by ai_features/comments_moderation.

The AI service lives at the repository root (``ai_features/comments_moderation``).
It returns APPROVE / REVIEW / REJECT decisions which map onto the review
workflow statuses. Model loading is lazy inside the service, and any failure
(missing optional ML dependencies, missing API key, model download errors)
fails closed into the human moderation queue rather than publishing blindly.
"""

import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from apps.reviews.enums import ReviewStatus

logger = logging.getLogger(__name__)

APPROVE = "APPROVE"
REVIEW = "REVIEW"
REJECT = "REJECT"

DECISION_STATUS = {
    APPROVE: ReviewStatus.PUBLISHED,
    REVIEW: ReviewStatus.PENDING,
    REJECT: ReviewStatus.REJECTED,
}

MAX_REASON_LENGTH = 255


@dataclass(frozen=True)
class ModerationResult:
    decision: str
    reason: str = ""

    @property
    def status(self):
        return DECISION_STATUS.get(self.decision, ReviewStatus.PENDING)


def _ensure_repo_root_on_path():
    """Make ``ai_features.comments_moderation`` importable from Django."""
    base_dir = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve().parents[3]))
    repo_root = base_dir.resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    return repo_root


def _load_backend():
    _ensure_repo_root_on_path()
    from ai_features.comments_moderation.src.moderation import moderate_comment

    return moderate_comment


def _invoke_moderation_backend(text):
    """Run the remote-branch moderation pipeline on a block of text."""
    moderate_comment = _load_backend()
    return moderate_comment(text)


def moderate_review_content(*, title="", body=""):
    """Screen review text and return a :class:`ModerationResult`.

    The review title and body are screened together so context-dependent
    decisions (quotation, condemnation, sarcasm) see the full comment.
    """
    text = "\n".join(
        part for part in ((title or "").strip(), (body or "").strip()) if part
    )
    if not text:
        return ModerationResult(REVIEW, "Empty review content")

    if not getattr(settings, "REVIEW_MODERATION_ENABLED", True):
        return ModerationResult(APPROVE, "Automatic moderation disabled")

    try:
        raw = _invoke_moderation_backend(text)
    except Exception as exc:  # noqa: BLE001 - fail closed on any backend error
        logger.exception("Review moderation unavailable; queuing for manual review")
        return ModerationResult(
            REVIEW, f"Automatic moderation unavailable ({type(exc).__name__})"
        )

    if not isinstance(raw, dict):
        logger.warning("Unexpected moderation backend response: %r", type(raw))
        return ModerationResult(REVIEW, "Unexpected moderation response")

    decision = str(raw.get("decision") or "").strip().upper()
    reason = str(raw.get("decision_reason") or "").strip()
    if decision not in DECISION_STATUS:
        logger.warning("Unexpected moderation decision: %r", decision)
        return ModerationResult(
            REVIEW, reason or "Unexpected moderation decision"
        )

    return ModerationResult(decision, reason[:MAX_REASON_LENGTH])
