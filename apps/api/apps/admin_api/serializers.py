"""Small serialization, pagination, and parameter-parsing helpers."""

import uuid
from decimal import Decimal

from django.utils.dateparse import parse_date

from .decorators import ApiError


def money(value):
    """Serialize a Decimal amount as a fixed 2-decimal string (or None)."""
    if value is None:
        return None
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return f"{value:.2f}"


def iso(value):
    return value.isoformat() if value is not None else None


def parse_bool_query(raw, name):
    if raw is None or raw == "":
        return None
    lowered = str(raw).strip().lower()
    if lowered in ("true", "1", "yes", "on"):
        return True
    if lowered in ("false", "0", "no", "off"):
        return False
    raise ApiError(f"Invalid {name} filter.")


def parse_date_query(request, name):
    raw = request.GET.get(name)
    if not raw:
        return None
    parsed = parse_date(raw)
    if parsed is None:
        raise ApiError(f"Invalid {name} date; expected YYYY-MM-DD.")
    return parsed


def get_page_params(request, *, default_page_size=25, max_page_size=100):
    raw_page = request.GET.get("page") or "1"
    raw_size = (
        request.GET.get("page_size")
        or request.GET.get("pageSize")
        or str(default_page_size)
    )
    try:
        page = int(raw_page)
        page_size = int(raw_size)
    except (TypeError, ValueError):
        raise ApiError("Invalid pagination parameters.") from None
    if page < 1:
        page = 1
    if page_size < 1:
        page_size = default_page_size
    page_size = min(page_size, max_page_size)
    return page, page_size


def paginate_list(queryset_or_list, page, page_size):
    """Return (rows, count, total_pages) without raising on out-of-range pages."""
    if hasattr(queryset_or_list, "count"):
        count = queryset_or_list.count()
        total_pages = max(1, (count + page_size - 1) // page_size)
        start = (page - 1) * page_size
        rows = (
            list(queryset_or_list[start:start + page_size])
            if start < count
            else []
        )
        return rows, count, total_pages
    items = list(queryset_or_list)
    count = len(items)
    total_pages = max(1, (count + page_size - 1) // page_size)
    start = (page - 1) * page_size
    return items[start:start + page_size], count, total_pages


def paged_payload(results, *, count, page, page_size, total_pages):
    return {
        "count": count,
        "page": page,
        "pageSize": page_size,
        "totalPages": total_pages,
        "results": results,
    }


def parse_uuid_list(values, *, message="Select at least one item."):
    if not isinstance(values, list) or not values:
        raise ApiError(message)
    parsed = []
    for raw in values:
        try:
            parsed.append(uuid.UUID(str(raw)))
        except (ValueError, TypeError, AttributeError):
            raise ApiError("Invalid id in selection.") from None
    return parsed


def parse_int_list(values, *, message="Select at least one item."):
    if not isinstance(values, list) or not values:
        raise ApiError(message)
    parsed = []
    for raw in values:
        if isinstance(raw, bool):
            raise ApiError("Invalid id in selection.")
        try:
            parsed.append(int(raw))
        except (TypeError, ValueError):
            raise ApiError("Invalid id in selection.") from None
    return parsed
