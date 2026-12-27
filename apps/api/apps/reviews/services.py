"""Shared review moderation operations for admin and future API/worker code."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.admin_utils import log_bulk_action
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review


def moderate_reviews(queryset, target_status, *, request=None, label=None):
    """Update status on selected reviews, stamp `updated_at`, and log the action."""
    if target_status not in ReviewStatus.values:
        raise ValidationError(f"Unknown review status: {target_status!r}.")
    with transaction.atomic():
        count = queryset.update(status=target_status, updated_at=timezone.now())
    if request is not None:
        log_bulk_action(
            request, Review, queryset, label or f"Set status to {target_status}"
        )
    return count
