from django.db import models

from apps.accounts.models import User
from apps.core.models import TimestampedModel
from apps.reviews.models.review import Review


class ReviewHelpfulVote(TimestampedModel):
    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name="helpful_votes",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="review_helpful_votes",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["review", "user"],
                name="unique_helpful_vote_per_user_review",
            ),
        ]
        indexes = [
            models.Index(fields=["review"], name="review_vote_review_idx"),
        ]

    def __str__(self):
        return f"{self.user} found review #{self.review_id} helpful"
