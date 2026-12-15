from django.core.validators import MinValueValidator
from django.db import models

from apps.accounts.models import User
from apps.catalog.models import Book
from apps.core.models import TimestampedModel
from apps.reviews.enums import ReviewStatus


class Review(TimestampedModel):
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="reviews"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="reviews"
    )
    status = models.CharField(
        max_length=11,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING
    )
    rating = models.SmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )
    title = models.CharField(max_length=127)
    body = models.TextField(
        null=True,
        blank=True
    )

    def __str__(self):
        return self.title