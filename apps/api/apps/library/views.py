"""Protected PDF byte-range delivery.

The client sends its session cookie plus a short-lived signed reader ticket in
`Authorization: Bearer <ticket>`. Every request — including every PDF.js range
request — rechecks the current entitlement before streaming bytes from private
B2 storage.
"""

import re
import urllib.parse

from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.catalog.backblaze import B2Client, B2Error, B2HTTPError
from apps.catalog.models import DigitalAsset
from apps.library.models import Entitlement
from apps.library.reader import (
    RangeNotSatisfiable,
    ReaderTicketError,
    parse_range_header,
    reader_enabled,
    verify_reader_ticket,
)
from apps.library.services.access import can_read_asset

CHUNK_SIZE = 64 * 1024
_RANGE_RE = re.compile(r"^[Bb]earer\s+(.+)$")


def _error(code, status, message=None, *, extra_headers=None):
    response = JsonResponse(
        {"error": code, "message": message or code},
        status=status,
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    for key, value in (extra_headers or {}).items():
        response[key] = value
    return response


def _bearer_token(request):
    header = request.headers.get("Authorization", "")
    match = _RANGE_RE.match(header.strip())
    return match.group(1).strip() if match else ""


def _denial_code(entitlement):
    if entitlement is not None:
        now = timezone.now()
        if entitlement.status == Entitlement.Status.REVOKED:
            return "access_revoked"
        if entitlement.expires_at is not None and entitlement.expires_at <= now:
            return "access_expired"
    return "access_denied"


def _ascii_filename(name):
    cleaned = name.encode("ascii", "ignore").decode("ascii").replace('"', "")
    cleaned = cleaned.replace("\r", "").replace("\n", "")
    return cleaned or "book.pdf"


def _content_disposition(file_name):
    utf8_name = urllib.parse.quote(file_name or "book.pdf", safe="")
    return (
        f'inline; filename="{_ascii_filename(file_name)}"; '
        f"filename*=UTF-8''{utf8_name}"
    )


def _base_headers(asset):
    return {
        "Accept-Ranges": "bytes",
        "Content-Type": "application/pdf",
        "Content-Disposition": _content_disposition(asset.file_name),
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Vary": "Authorization, Cookie",
    }


def _stream_limited(upstream, *, skip=0, limit=None):
    """Yield at most `limit` bytes from upstream after discarding `skip` bytes."""
    try:
        remaining_skip = max(0, int(skip))
        remaining = limit
        while remaining is None or remaining > 0:
            chunk = upstream.read(CHUNK_SIZE)
            if not chunk:
                break
            if remaining_skip:
                if len(chunk) <= remaining_skip:
                    remaining_skip -= len(chunk)
                    continue
                chunk = chunk[remaining_skip:]
                remaining_skip = 0
            if remaining is not None:
                if len(chunk) > remaining:
                    chunk = chunk[:remaining]
                remaining -= len(chunk)
            if chunk:
                yield chunk
    finally:
        upstream.close()


@require_http_methods(["GET", "HEAD"])
def reader_asset_content(request, asset_id):
    if not reader_enabled():
        return _error("reader_disabled", 404, "The reader is not available.")

    asset = DigitalAsset.objects.filter(
        pk=asset_id,
        format=DigitalAsset.Format.PDF,
    ).first()
    if asset is None:
        return _error("asset_not_found", 404, "Asset not found.")

    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or not user.is_active:
        return _error("authentication_required", 401, "Sign in to read this book.")

    token = _bearer_token(request)
    try:
        payload = verify_reader_ticket(token)
    except ReaderTicketError:
        return _error("invalid_ticket", 401, "Reading session expired. Please retry.")

    if payload["sub"] != str(user.pk) or payload["asset"] != str(asset.pk):
        return _error("invalid_ticket", 401, "Reading session is not valid.")

    try:
        entitlement = Entitlement.objects.filter(
            pk=payload["ent"],
            user=user,
            book_id=asset.book_id,
            scope=Entitlement.Scope.BOOK,
        ).first()
    except (ValidationError, ValueError):
        return _error("invalid_ticket", 401, "Reading session is not valid.")
    granted = can_read_asset(user, asset, entitlement=entitlement)
    if granted is None:
        return _error(
            _denial_code(entitlement),
            403,
            "You no longer have access to this book.",
        )

    total = asset.size_bytes
    try:
        byte_range = parse_range_header(request.headers.get("Range"), total)
    except RangeNotSatisfiable:
        return _error(
            "range_not_satisfiable",
            416,
            "Requested range is not satisfiable.",
            extra_headers={"Content-Range": f"bytes */{total}", "Accept-Ranges": "bytes"},
        )

    headers = _base_headers(asset)
    if request.method == "HEAD":
        if byte_range is None:
            headers["Content-Length"] = str(total)
            response = HttpResponse(status=200)
        else:
            start, end = byte_range
            headers["Content-Length"] = str(end - start + 1)
            headers["Content-Range"] = f"bytes {start}-{end}/{total}"
            response = HttpResponse(status=206)
        for key, value in headers.items():
            response[key] = value
        return response

    upstream_headers = {}
    if byte_range is not None:
        upstream_headers["Range"] = f"bytes={byte_range[0]}-{byte_range[1]}"

    try:
        upstream = B2Client().open_download(asset.storage_key, headers=upstream_headers)
    except B2HTTPError as exc:
        if exc.status == 404:
            return _error("asset_unavailable", 404, "Asset is unavailable.")
        if exc.status == 416:
            return _error(
                "range_not_satisfiable",
                416,
                "Requested range is not satisfiable.",
                extra_headers={
                    "Content-Range": f"bytes */{total}",
                    "Accept-Ranges": "bytes",
                },
            )
        return _error("storage_unavailable", 502, "Could not load this book right now.")
    except B2Error:
        return _error("storage_unavailable", 502, "Could not load this book right now.")

    upstream_status = getattr(upstream, "status", None) or upstream.getcode()
    if upstream_status not in (200, 206):
        upstream.close()
        return _error("storage_unavailable", 502, "Could not load this book right now.")

    if byte_range is None:
        headers["Content-Length"] = str(total)
        response = StreamingHttpResponse(
            _stream_limited(upstream, limit=total),
            status=200,
            content_type="application/pdf",
        )
        for key, value in headers.items():
            response[key] = value
        return response

    start, end = byte_range
    wanted = end - start + 1
    headers["Content-Length"] = str(wanted)
    headers["Content-Range"] = f"bytes {start}-{end}/{total}"
    if upstream_status == 206:
        stream = _stream_limited(upstream, limit=wanted)
    else:
        # Upstream ignored Range and returned the whole file: trim locally.
        stream = _stream_limited(upstream, skip=start, limit=wanted)
    response = StreamingHttpResponse(
        stream,
        status=206,
        content_type="application/pdf",
    )
    for key, value in headers.items():
        response[key] = value
    return response
