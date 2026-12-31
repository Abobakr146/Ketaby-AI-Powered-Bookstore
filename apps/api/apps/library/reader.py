"""Short-lived signed reader tickets and byte-range parsing."""

from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.utils import timezone

READER_TICKET_SALT = "ketaby.reader.session.v1"
READER_TICKET_TTL_SECONDS = 15 * 60


class ReaderTicketError(Exception):
    pass


class ReaderAccessDenied(Exception):
    pass


class RangeNotSatisfiable(Exception):
    pass


def reader_enabled():
    return bool(getattr(settings, "PDF_READER_ENABLED", True))


def _ticket_ttl_seconds():
    return int(
        getattr(
            settings, "PDF_READER_TICKET_TTL_SECONDS", READER_TICKET_TTL_SECONDS
        )
    )


def issue_reader_ticket(user, entitlement, asset, *, now=None):
    """Return `(ticket, expires_at)` for an already-authorized user/asset pair.

    The ticket is signed but never trusted on its own: every content request
    re-runs the access check against the database.
    """
    now = now or timezone.now()
    if entitlement.expires_at is not None and entitlement.expires_at <= now:
        raise ReaderAccessDenied("This reading access has expired.")

    expires_at = now + timedelta(seconds=_ticket_ttl_seconds())
    if entitlement.expires_at is not None and entitlement.expires_at < expires_at:
        expires_at = entitlement.expires_at

    payload = {
        "sub": str(user.pk),
        "ent": str(entitlement.pk),
        "asset": str(asset.pk),
        "exp": int(expires_at.timestamp()),
    }
    ticket = signing.dumps(payload, salt=READER_TICKET_SALT, compress=True)
    return ticket, expires_at


def verify_reader_ticket(ticket, *, now=None):
    """Validate signature/expiry and return the payload, else ReaderTicketError."""
    if not ticket or not isinstance(ticket, str):
        raise ReaderTicketError("Missing reader ticket.")
    max_age = _ticket_ttl_seconds() + 60
    try:
        payload = signing.loads(ticket, salt=READER_TICKET_SALT, max_age=max_age)
    except signing.SignatureExpired as exc:
        raise ReaderTicketError("Reader ticket expired.") from exc
    except signing.BadSignature as exc:
        raise ReaderTicketError("Invalid reader ticket.") from exc

    now_ts = (now or timezone.now()).timestamp()
    try:
        exp = int(payload["exp"])
        for key in ("sub", "ent", "asset"):
            if not isinstance(payload.get(key), str) or not payload[key]:
                raise ValueError(key)
    except (KeyError, TypeError, ValueError) as exc:
        raise ReaderTicketError("Invalid reader ticket.") from exc
    if now_ts >= exp:
        raise ReaderTicketError("Reader ticket expired.")
    return payload


def parse_range_header(header, size):
    """Parse a single HTTP byte range against `size`.

    Returns None when no Range header is present, else `(start, end)` inclusive.
    Raises RangeNotSatisfiable for malformed, multi-range, or out-of-bounds
    requests (including a zero-length asset, though assets are > 0 bytes).
    """
    if not header:
        return None
    if size is None or size <= 0:
        raise RangeNotSatisfiable()
    value = header.strip()
    if not value.lower().startswith("bytes="):
        raise RangeNotSatisfiable()
    spec = value[6:].strip()
    if "," in spec or "-" not in spec:
        raise RangeNotSatisfiable()
    start_text, end_text = spec.split("-", 1)
    start_text = start_text.strip()
    end_text = end_text.strip()
    if not start_text and not end_text:
        raise RangeNotSatisfiable()

    if not start_text:
        # Suffix range: last N bytes.
        if not end_text.isdigit():
            raise RangeNotSatisfiable()
        suffix = int(end_text)
        if suffix <= 0:
            raise RangeNotSatisfiable()
        start = max(size - suffix, 0)
        end = size - 1
    else:
        if not start_text.isdigit() or (end_text and not end_text.isdigit()):
            raise RangeNotSatisfiable()
        start = int(start_text)
        end = int(end_text) if end_text else size - 1
        if start >= size or end < start:
            raise RangeNotSatisfiable()
        end = min(end, size - 1)
    return start, end
