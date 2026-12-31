"""Order status transitions shared by Django admin and future API/worker code.

`createOrder` in apps/graphql/mutations.py decrements Book.stock atomically.
Cancelling an order is the only path that restores that stock, so the transition
is serialized on the order row and guarded against double-restocking.
"""

from django.contrib import messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import F

from apps.catalog.models import Book
from apps.orders.models import Order

ALLOWED_TRANSITIONS = {
    Order.Status.PENDING: {Order.Status.PLACED, Order.Status.CANCELLED},
    Order.Status.PLACED: {Order.Status.FULFILLED, Order.Status.CANCELLED},
    Order.Status.FULFILLED: set(),
    Order.Status.CANCELLED: set(),
}


class InvalidOrderTransition(ValueError):
    """Raised when an order cannot move to the requested status."""


def transition_order(
    order, target_status, *, request=None, reason="", log=True, warnings=None
):
    """Move `order` to `target_status` and restore stock on cancellation.

    Returns the updated Order. `request` (when supplied by the admin) is used
    to emit a django_admin_log entry and (for legacy admin callers that do not
    pass `warnings`) to warn about line items whose book has been deleted.
    `warnings`, when a list is supplied, receives those messages instead of
    django.contrib.messages so JSON APIs can surface them. `log=False` lets
    callers that already emit an admin log entry skip the extra record.
    """
    if target_status not in Order.Status.values:
        raise InvalidOrderTransition(f"Unknown order status: {target_status!r}")

    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        current = locked.status
        if current == target_status:
            raise InvalidOrderTransition(
                f"Order #{locked.pk} is already {current}."
            )
        if target_status not in ALLOWED_TRANSITIONS.get(current, set()):
            raise InvalidOrderTransition(
                f"Cannot transition order #{locked.pk} from {current} to {target_status}."
            )

        locked.status = target_status
        locked.save(update_fields=["status", "updated_at"])

        if target_status == Order.Status.CANCELLED:
            _restore_stock(locked, request=request, warnings=warnings)
            from apps.library.services.entitlements import revoke_for_order

            revoke_for_order(locked, reason=reason or f"Order #{locked.pk} cancelled")
        elif (
            current == Order.Status.PENDING
            and target_status == Order.Status.PLACED
        ):
            from apps.library.services.entitlements import (
                activate_pending_for_order,
                grant_for_order,
            )

            activate_pending_for_order(locked)
            # Also cover items that only gained a PDF asset after the order was
            # created; already-linked items are skipped.
            grant_for_order(locked)

        if log and request is not None:
            change_message = f"Changed status from {current} to {target_status}."
            if reason:
                change_message += f" Reason: {reason}"
            user = getattr(request, "user", None)
            if user is not None and getattr(user, "is_authenticated", False):
                LogEntry.objects.log_action(
                    user_id=user.pk,
                    content_type_id=ContentType.objects.get_for_model(Order).pk,
                    object_id=locked.pk,
                    object_repr=str(locked),
                    action_flag=CHANGE,
                    change_message=change_message,
                )

    return locked


def _restore_stock(order, *, request=None, warnings=None):
    """Add each physical line item's quantity back, skipping deleted books.

    Ebooks are digital licences with no stock reservation, so they are skipped.
    """
    missing_lines = 0
    for item in order.items.select_related("book"):
        if item.book_id is None:
            missing_lines += 1
            continue
        if item.book is not None and item.book.is_ebook:
            continue
        # F() avoids a read-modify-write race with concurrent checkout.
        updated = Book.objects.filter(pk=item.book_id).update(
            stock=F("stock") + item.quantity
        )
        if not updated:
            missing_lines += 1

    if not missing_lines:
        return
    text = (
        f"Order #{order.pk}: skipped restock for {missing_lines} line item(s) "
        "whose book no longer exists."
    )
    if warnings is not None:
        warnings.append(text)
    elif request is not None:
        messages.warning(request, text, fail_silently=True)
