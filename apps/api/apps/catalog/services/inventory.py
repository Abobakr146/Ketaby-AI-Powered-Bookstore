"""Bulk stock, price, and status operations for catalog admin."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalog.enums import BookStatus
from apps.catalog.models import Book

LOW_STOCK_THRESHOLD = 5

BULK_STATUS_ACTIONS = {
    "publish": (BookStatus.PUBLISHED, "Publish"),
    "unpublish": (BookStatus.UNPUBLISHED, "Unpublish"),
    "block": (BookStatus.BLOCKED, "Block"),
    "draft": (BookStatus.DRAFT, "Mark draft"),
}
BULK_VALUE_ACTIONS = ("set_stock", "restock", "set_price")
BULK_ACTIONS = tuple(BULK_STATUS_ACTIONS) + BULK_VALUE_ACTIONS


def _non_negative(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(f"Enter a valid non-negative {field}.") from None
    if number < 0:
        raise ValidationError(f"{field.capitalize()} cannot be negative.")


def set_stock(book_ids, quantity):
    """Set absolute stock for the given books."""
    _non_negative(quantity, "stock")
    with transaction.atomic():
        return Book.objects.filter(pk__in=book_ids).update(stock=int(quantity))


def restock(book_ids, quantity):
    """Add `quantity` units to each book atomically via F()."""
    _non_negative(quantity, "stock")
    with transaction.atomic():
        return Book.objects.filter(pk__in=book_ids).update(
            stock=F("stock") + int(quantity)
        )


def set_price(book_ids, price):
    """Set price for the given books."""
    _non_negative(price, "price")
    with transaction.atomic():
        return Book.objects.filter(pk__in=book_ids).update(price=Decimal(str(price)))


def set_status(book_ids, status):
    """Set publication status for the given books."""
    if status not in BookStatus.values:
        raise ValidationError(f"Unknown book status: {status!r}.")
    with transaction.atomic():
        return Book.objects.filter(pk__in=book_ids).update(
            status=status, updated_at=timezone.now()
        )


def _whole_number(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(f"Enter a valid {field}.") from None
    if not number.is_finite() or number != number.to_integral_value():
        raise ValidationError(f"{field.capitalize()} must be a whole number.")
    return int(number)


def publication_warnings(books):
    """Warnings shown when publishing titles with no price or no stock."""
    broken = [book.title for book in books if book.price is None or book.stock == 0]
    if not broken:
        return []
    listed = ", ".join(broken[:5]) + ("…" if len(broken) > 5 else "")
    return [
        f"Published {len(broken)} book(s) with no price or no stock: {listed}. "
        "Checkout will reject them until fixed."
    ]


def bulk_apply(ids, operation, value=None):
    """Apply a catalog bulk action and return count, label, and warnings.

    Reuses the atomic stock/price/status primitives above; callers (admin API)
    are responsible for audit logging.
    """
    ids = list(ids)
    if not ids:
        raise ValidationError("No books selected.")
    if operation in BULK_STATUS_ACTIONS:
        status, label = BULK_STATUS_ACTIONS[operation]
        count = set_status(ids, status)
        warnings = []
        if status == BookStatus.PUBLISHED:
            warnings = publication_warnings(Book.objects.filter(pk__in=ids))
        return {"updated": count, "label": label, "warnings": warnings}
    if operation == "set_stock":
        quantity = _whole_number(value, "stock")
        count = set_stock(ids, quantity)
        return {
            "updated": count,
            "label": f"Set stock to {quantity}",
            "warnings": [],
        }
    if operation == "restock":
        quantity = _whole_number(value, "stock")
        count = restock(ids, quantity)
        return {
            "updated": count,
            "label": f"Restock by {quantity}",
            "warnings": [],
        }
    if operation == "set_price":
        try:
            price = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValidationError("Enter a valid price.") from None
        count = set_price(ids, price)
        return {
            "updated": count,
            "label": f"Set price to {price}",
            "warnings": [],
        }
    raise ValidationError("Unknown bulk operation.")
