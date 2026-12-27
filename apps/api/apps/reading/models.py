"""Per-user reading state keyed to immutable digital asset versions."""

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils import timezone

from apps.catalog.models import Book, DigitalAsset
from apps.core.models.timestamped import TimestampedModel
from apps.core.models.uuid import UUIDModel


class ReadingProgress(UUIDModel, TimestampedModel):
    """Latest saved position for one user on one asset version."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reading_progress",
    )
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="reading_progress"
    )
    asset = models.ForeignKey(
        DigitalAsset, on_delete=models.CASCADE, related_name="reading_progress"
    )
    # {"page": <positive int>, "offsetRatio": <0..1, optional>}
    locator = models.JSONField(default=dict)
    progress_bps = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(10000)]
    )
    last_read_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "asset"), name="reading_progress_unique_user_asset"
            ),
            models.CheckConstraint(
                condition=models.Q(progress_bps__lte=10000),
                name="reading_progress_bps_range",
            ),
        ]
        indexes = [
            models.Index(
                fields=("user", "-last_read_at", "-id"),
                name="reading_prog_user_recent_idx",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.asset_id} · page {self.locator.get('page', '?')}"


class Bookmark(UUIDModel, TimestampedModel):
    """A named location in a user's digital book."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reading_bookmarks",
    )
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="reading_bookmarks"
    )
    asset = models.ForeignKey(
        DigitalAsset, on_delete=models.CASCADE, related_name="reading_bookmarks"
    )
    locator = models.JSONField(default=dict)
    label = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=("user", "book", "-created_at"),
                name="reading_bookmark_user_book_idx",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.asset_id} · {self.label or self.locator}"
