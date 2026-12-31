from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.accounts.enums import ReadingStatus
from apps.catalog.models import Book
from apps.core.models.timestamped import TimestampedModel


class UserBook(TimestampedModel):
    """A book on a reader's shelf: list status, their rating, finish date."""

    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="reading_list"
    )
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="readers"
    )
    status = models.CharField(
        max_length=20,
        choices=ReadingStatus.choices,
        default=ReadingStatus.WANT_TO_READ,
    )
    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    finished_date = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "book"], name="unique_user_book_entry"
            )
        ]

    def __str__(self):
        return f"{self.user} -> {self.book.title} ({self.status})"
