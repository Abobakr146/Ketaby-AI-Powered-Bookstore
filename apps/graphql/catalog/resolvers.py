from apps.catalog.enums import BookStatus
from apps.catalog.models import Book


def resolve_books(info, offset, limit):
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    return (
        Book.objects
        .filter(status=BookStatus.PUBLISHED)
        .select_related("publisher")
        .prefetch_related("author")
        .order_by("id")[offset:offset+limit]
    )

def resolve_book(info, id):
    return (
        Book.objects
        .filter(id=id, status=BookStatus.PUBLISHED)
        .select_related("publisher")
        .prefetch_related("author")
        .first()
    )
