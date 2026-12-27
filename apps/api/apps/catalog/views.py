"""Serve private Backblaze B2 book assets through stable, authenticated URLs.

The bucket is private, so raw B2 URLs return 401 in a browser. These views
resolve a catalogued book's B2 file name and either redirect to a short-lived
signed B2 URL (covers) or stream the file with Content-Disposition (PDFs).
"""

import urllib.parse

from django.http import Http404, HttpResponseRedirect, StreamingHttpResponse

from apps.catalog.backblaze import B2Client, B2Error
from apps.catalog.models import Book

CHUNK_SIZE = 64 * 1024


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


def b2_pdf(request, slug):
    """Stream the book's PDF from B2 as an attachment."""
    book, file_name = _book_with_asset(slug, "b2_pdf_file")
    try:
        upstream = B2Client().open_download(file_name)
    except B2Error as exc:
        raise Http404(str(exc)) from exc

    ascii_name = file_name.encode("ascii", "ignore").decode("ascii").replace('"', "") or "book.pdf"
    utf8_name = urllib.parse.quote(file_name, safe="")
    content_length = upstream.headers.get("Content-Length")

    def chunks():
        try:
            while True:
                chunk = upstream.read(CHUNK_SIZE)
                if not chunk:
                    break
                yield chunk
        finally:
            upstream.close()

    response = StreamingHttpResponse(
        chunks(), content_type="application/pdf", status=200
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}'
    )
    if content_length:
        response["Content-Length"] = content_length
    return response
