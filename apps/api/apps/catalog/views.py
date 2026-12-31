"""Redirect public cover requests to short-lived signed B2 URLs.

Book PDFs are deliberately not served here: the old anonymous download view
was removed in favour of `apps.library.views.reader_asset_content`, which
enforces entitlements and supports byte ranges.
"""

from django.http import Http404, HttpResponseRedirect

from apps.catalog.backblaze import B2Client, B2Error
from apps.catalog.models import Book


def _book_with_asset(slug, file_key):
    book = Book.objects.filter(slug=slug).first()
    if book is None:
        raise Http404("Book not found.")
    file_name = (book.meta_data or {}).get(file_key)
    if not file_name:
        raise Http404("Asset not available for this book.")
    return book, file_name


def b2_cover(request, slug):
    """Redirect to a time-limited signed B2 URL for the book's cover image."""
    _, file_name = _book_with_asset(slug, "b2_cover_file")
    try:
        url = B2Client().signed_url(file_name)
    except B2Error as exc:
        raise Http404(str(exc)) from exc
    response = HttpResponseRedirect(url)
    response["Cache-Control"] = "private, max-age=300"
    return response
