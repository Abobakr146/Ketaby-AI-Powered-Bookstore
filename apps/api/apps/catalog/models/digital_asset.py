"""Immutable digital book files stored in private object storage.

A `DigitalAsset` row describes one uploaded file version. Storage coordinates
(bucket/key) are never exposed to public APIs or rendered in the browser.
Replacing a file creates a new row with a new key; the old row is retired
(`is_active=False`) but stays linked to existing entitlements.
"""

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

from apps.catalog.models.book import Book
from apps.core.models.timestamped import CreatedAtModel
from apps.core.models.uuid import UUIDModel


class DigitalAsset(UUIDModel, CreatedAtModel):
    class Format(models.TextChoices):
        PDF = "pdf", "PDF"
        EPUB = "epub", "EPUB"
        ZIP = "zip", "ZIP"

    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="digital_assets"
    )
    storage_bucket = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=1024)
    file_name = models.CharField(max_length=512)
    format = models.CharField(
        max_length=10, choices=Format.choices, default=Format.PDF
    )
    mime_type = models.CharField(max_length=127, default="application/pdf")
    size_bytes = models.PositiveBigIntegerField(validators=[MinValueValidator(1)])
    sha256 = models.CharField(
        max_length=64,
        validators=[
            RegexValidator(
                regex=r"^[0-9a-f]{64}$",
                message="SHA-256 must be 64 lowercase hexadecimal characters.",
            )
        ],
    )
    version_label = models.CharField(max_length=64)
    is_active = models.BooleanField(default=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("book_id", "position", "-created_at")
        constraints = [
            models.UniqueConstraint(
                fields=("storage_bucket", "storage_key"),
                name="digital_asset_unique_storage_object",
            ),
            models.CheckConstraint(
                condition=models.Q(size_bytes__gt=0),
                name="digital_asset_size_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=("book", "is_active"), name="digital_asset_book_active_idx"
            ),
        ]

    def __str__(self):
        return f"{self.book_id} · {self.format} · {self.version_label}"
