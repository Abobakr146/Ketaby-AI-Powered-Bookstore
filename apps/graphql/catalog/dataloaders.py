from django.db import models
from graphql_sync_dataloaders import SyncDataLoader

from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

def load_book_review_summaries(book_ids):
    rows = (
        Review.objects
        .filter(book_id__in=book_ids, status=ReviewStatus.PUBLISHED)
        .values("book_id")
        .annotate(
            total_reviews=models.Count("id"),
            average_rating=models.Avg("rating")
        )
    )

    by_id = {row["book_id"]: row for row in rows}

    return [
        by_id.get(book_id, {"total_reviews": 0, "average_rating": None}) for book_id in book_ids
    ]

def make_review_summary_loader():
    return SyncDataLoader(load_book_review_summaries)
