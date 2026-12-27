from django.db import models

from .filters import annotate_review_stats

SORTS = {"best", "rating", "price-asc", "price-desc", "newest", "title"}


def apply_books_sort(qs, sort=None):
    if sort == "rating":
        if "_avg_rating" not in qs.query.annotations:
            qs = annotate_review_stats(qs)
        return qs.order_by(
            models.F("_avg_rating").desc(nulls_last=True), "title"
        )
    if sort == "price-asc":
        return qs.order_by(models.F("price").asc(nulls_last=True), "title")
    if sort == "price-desc":
        return qs.order_by(models.F("price").desc(nulls_last=True), "title")
    if sort == "newest":
        return qs.order_by(
            models.F("publication_date").desc(nulls_last=True), "title"
        )
    if sort == "title":
        return qs.order_by("title")
    # "best" / default: stable catalog order
    return qs.order_by("title")
