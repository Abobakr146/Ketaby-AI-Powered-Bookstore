from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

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
        default=ReviewStatus.PUBLISHED
    )
    rating = models.SmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title = models.CharField(max_length=127, blank=True, default="")
    body = models.TextField(blank=True, default="")
    verified_purchase = models.BooleanField(default=False)
    moderation_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=1) & Q(rating__lte=5),
                name="review_rating_1_to_5",
            ),
            models.UniqueConstraint(
                fields=["user", "book"],
                name="unique_review_per_user_book",
            ),
        ]
        indexes = [
            models.Index(
                fields=["book", "status", "-created_at"],
                name="review_book_status_recent",
            ),
        ]

    def __str__(self):
        return self.title or f"{self.user} on {self.book}"