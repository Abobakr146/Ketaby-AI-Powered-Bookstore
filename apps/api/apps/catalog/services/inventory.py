"""Bulk stock, price, and status operations for catalog admin."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalog.enums import BookStatus
from apps.catalog.models import Book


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
