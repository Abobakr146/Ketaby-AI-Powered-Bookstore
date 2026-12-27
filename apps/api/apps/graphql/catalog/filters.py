from django.db import models


def annotate_review_stats(qs):
    return qs.annotate(
        _avg_rating=models.Avg(
            "reviews__rating",
            filter=models.Q(reviews__status="published"),
        ),
        _review_count=models.Count(
            "reviews__id",
            filter=models.Q(reviews__status="published"),
            distinct=True,
        ),
    )


def apply_books_filters(qs, search=None, category_slug=None, language_code=None, format=None, min_rating=None):
    if search:
        qs = qs.filter(
            models.Q(title__icontains=search)
            | models.Q(description__icontains=search)
            | models.Q(author__name__icontains=search)
            | models.Q(category__name__icontains=search)
            | models.Q(publisher__name__icontains=search)
        )
    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if language_code:
        qs = qs.filter(language__code=language_code)
    if format:
        qs = qs.filter(format=format)
    if min_rating:
        if "_avg_rating" not in qs.query.annotations:
            qs = annotate_review_stats(qs)
        qs = qs.filter(_avg_rating__gte=min_rating)
    return qs.distinct()
