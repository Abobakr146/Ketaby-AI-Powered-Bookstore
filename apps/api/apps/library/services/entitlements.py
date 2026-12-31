"""Entitlement lifecycle: grant on signed-in orders, revoke on cancel/staff action."""

from collections import defaultdict

from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import DigitalAsset
from apps.library.models import Entitlement, EntitlementAsset
from apps.orders.models import Order


def reader_assets_for_books(book_ids, *, active_only=True):
    """Return active PDF assets grouped by book id."""
    assets = DigitalAsset.objects.filter(
        book_id__in=book_ids, format=DigitalAsset.Format.PDF
    )
    if active_only:
        assets = assets.filter(is_active=True)
    grouped = defaultdict(list)
    for asset in assets.order_by("book_id", "position", "created_at"):
        grouped[asset.book_id].append(asset)
    return grouped


def books_with_reader_assets(book_ids):
    """Book ids (among `book_ids`) that currently have an active PDF asset."""
    return set(
        DigitalAsset.objects.filter(
            book_id__in=book_ids,
            format=DigitalAsset.Format.PDF,
            is_active=True,
        )
        .values_list("book_id", flat=True)
        .distinct()
    )


def _link_entitlement_assets(entitlement, assets, book_id):
    """Attach `assets` to `entitlement` without duplicating existing links."""
    if not assets:
        return 0
    existing_ids = set(
        EntitlementAsset.objects.filter(entitlement=entitlement).values_list(
            "asset_id", flat=True
        )
    )
    links = [
        EntitlementAsset(entitlement=entitlement, asset=asset, book_id=book_id)
        for asset in assets
        if asset.pk not in existing_ids
    ]
    if links:
        EntitlementAsset.objects.bulk_create(links, ignore_conflicts=True)
    return len(links)


def link_asset_to_unlinked_entitlements(asset):
    """Attach a newly registered asset to purchases that had no file yet.

    Entitlements already linked to an older asset keep that captured version;
    only unlinked (pre-order/pre-import) entitlements gain the newly added file.
    """
    if asset is None or asset.format != DigitalAsset.Format.PDF:
        return 0
    entitlements = list(
        Entitlement.objects.filter(
            book_id=asset.book_id,
            status__in=(Entitlement.Status.PENDING, Entitlement.Status.ACTIVE),
            assets__isnull=True,
        )
        .distinct()
        .order_by("pk")
    )
    if not entitlements:
        return 0
    EntitlementAsset.objects.bulk_create(
        [
            EntitlementAsset(
                entitlement=entitlement,
                asset=asset,
                book_id=asset.book_id,
            )
            for entitlement in entitlements
        ]
    )
    return len(entitlements)


def grant_for_order(order):
    """Grant entitlements for a signed-in order's digital line items.

    Ebook purchases always receive an entitlement so they appear in the user's
    library immediately, even if the PDF asset has not been registered yet
    (the asset is linked when it is added later). Legacy physical books still
    only get an entitlement when they carry a reader asset.

    Idempotent: an order item already linked to an entitlement is kept, and an
    unlinked entitlement is backfilled with newly available assets.
    """
    if not order.user_id:
        return []
    if order.status == Order.Status.CANCELLED:
        return []

    target_status = (
        Entitlement.Status.PENDING
        if order.status == Order.Status.PENDING
        else Entitlement.Status.ACTIVE
    )
    items = list(order.items.select_related("book").order_by("pk"))
    if not items:
        return []

    existing = {
        entitlement.order_item_id: entitlement
        for entitlement in Entitlement.objects.filter(
            order_item_id__in=[i.pk for i in items]
        )
    }
    assets_by_book = reader_assets_for_books(
        {item.book_id for item in items if item.book_id is not None}
    )
    now = timezone.now()
    granted = []

    for item in items:
        if item.book_id is None:
            continue
        assets = assets_by_book.get(item.book_id) or []
        current = existing.get(item.pk)
        if current is not None:
            has_links = EntitlementAsset.objects.filter(entitlement=current).exists()
            if not has_links and assets:
                _link_entitlement_assets(current, assets, item.book_id)
            continue
        book = item.book
        if not assets and (book is None or not book.is_ebook):
            continue
        entitlement = Entitlement.objects.create(
            user_id=order.user_id,
            scope=Entitlement.Scope.BOOK,
            book_id=item.book_id,
            order_item=item,
            status=target_status,
            granted_at=now if target_status == Entitlement.Status.ACTIVE else None,
        )
        _link_entitlement_assets(entitlement, assets, item.book_id)
        granted.append(entitlement)
    return granted


def activate_pending_for_order(order):
    """Activate pending entitlements when a pending order is placed."""
    if not order.user_id:
        return 0
    now = timezone.now()
    return Entitlement.objects.filter(
        order_item__order=order, status=Entitlement.Status.PENDING
    ).update(status=Entitlement.Status.ACTIVE, granted_at=now, updated_at=now)


def revoke_for_order(order, reason=""):
    """Revoke active/pending entitlements attached to cancelled order items.

    Already-revoked rows keep their original revocation time and reason.
    """
    now = timezone.now()
    text = (reason or f"Order #{order.pk} cancelled")[:255]
    return Entitlement.objects.filter(
        order_item__order=order,
        status__in=(Entitlement.Status.PENDING, Entitlement.Status.ACTIVE),
    ).update(
        status=Entitlement.Status.REVOKED,
        revoked_at=now,
        revocation_reason=text,
        updated_at=now,
    )


@transaction.atomic
def revoke_entitlement(entitlement, reason, *, actor=None, request=None):
    """Explicitly withdraw access. Effective immediately on the next range request."""
    locked = Entitlement.objects.select_for_update().get(pk=entitlement.pk)
    if locked.status == Entitlement.Status.REVOKED:
        return locked

    now = timezone.now()
    locked.status = Entitlement.Status.REVOKED
    locked.revoked_at = now
    locked.revocation_reason = (reason or "Access revoked")[:255]
    locked.save(
        update_fields=[
            "status",
            "revoked_at",
            "revocation_reason",
            "updated_at",
        ]
    )

    user = actor
    if request is not None:
        candidate = getattr(request, "user", None)
        if candidate is not None and getattr(candidate, "is_authenticated", False):
            user = candidate
    if user is not None and getattr(user, "is_authenticated", False):
        LogEntry.objects.log_action(
            user_id=user.pk,
            content_type_id=ContentType.objects.get_for_model(Entitlement).pk,
            object_id=str(locked.pk),
            object_repr=str(locked)[:200],
            action_flag=CHANGE,
            change_message=f"Revoked access. Reason: {locked.revocation_reason}",
        )
    return locked
