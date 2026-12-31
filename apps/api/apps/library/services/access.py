"""Single authority for "can this user read this asset?" decisions.

Ticket issuance, every byte-range request, progress writes, and `Book.readerAccess`
all resolve access through the helpers in this module.
"""

from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import DigitalAsset
from apps.library.models import Entitlement, EntitlementAsset
from apps.reading.models import ReadingProgress


def _active_entitlements_qs(user, now=None):
    if (
        not user
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
    ):
        return Entitlement.objects.none()
    now = now or timezone.now()
    return Entitlement.objects.filter(
        user=user,
        scope=Entitlement.Scope.BOOK,
        status=Entitlement.Status.ACTIVE,
        granted_at__lte=now,
        revoked_at__isnull=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))


def can_read_asset(user, asset, *, entitlement=None, now=None):
    """Return the active entitlement granting `asset` to `user`, or None."""
    # Retired assets stay readable when explicitly linked to an entitlement;
    # only the link + active entitlement state matter here.
    if asset is None or asset.format != DigitalAsset.Format.PDF:
        return None
    active = _active_entitlements_qs(user, now=now)
    links = EntitlementAsset.objects.filter(
        asset=asset,
        book_id=asset.book_id,
        entitlement__in=active,
    ).select_related("entitlement")
    if entitlement is not None:
        links = links.filter(entitlement_id=entitlement.pk)
    link = links.order_by("entitlement__granted_at", "entitlement_id").first()
    return link.entitlement if link else None


def select_reader_asset(user, book, requested_asset_id=None, *, now=None):
    """Pick the asset to open for `user` + `book`.

    Returns `(entitlement, asset)` or `(None, None)`. An explicit request must
    be linked to an active entitlement. Otherwise prefer the linked asset with
    saved progress, then active assets by position, then linked retired assets.
    """
    active = _active_entitlements_qs(user, now=now)
    links = (
        EntitlementAsset.objects.filter(
            book_id=book.pk,
            entitlement__in=active,
            asset__format=DigitalAsset.Format.PDF,
        )
        .select_related("asset", "entitlement")
        .order_by("-entitlement__granted_at", "entitlement_id")
    )
    if requested_asset_id is not None:
        links = links.filter(asset_id=requested_asset_id)

    permitted = {}
    for link in links:
        current = permitted.get(link.asset_id)
        if current is None or link.entitlement.granted_at > current[0].granted_at:
            permitted[link.asset_id] = (link.entitlement, link.asset)
    if not permitted:
        return None, None

    if requested_asset_id is not None:
        return permitted.get(requested_asset_id, (None, None))

    latest_progress = (
        ReadingProgress.objects.filter(
            user=user, book_id=book.pk, asset_id__in=permitted.keys()
        )
        .order_by("-last_read_at", "-id")
        .first()
    )
    if latest_progress is not None:
        return permitted[latest_progress.asset_id]

    entitlement, asset = max(
        permitted.values(),
        key=lambda pair: (
            pair[1].is_active,
            pair[1].position,
            pair[1].created_at,
            str(pair[1].pk),
        ),
    )
    return entitlement, asset


def library_entries(user, limit=100):
    """All owned books, one entry per book.

    Returns dicts `{book, asset, asset_id, entitlement, progress}` ordered by
    most recent reading activity, then most recently granted access. Owned
    ebooks appear immediately even before a PDF asset is registered; those
    entries have `asset=None`, `asset_id=None`, and `progress=None` until the
    asset is linked. Unread owned books are included with `progress=None`; a
    book read on a retired (but still permitted) asset keeps that asset and
    progress.
    """
    limit = max(1, min(int(limit or 100), 200))
    active = _active_entitlements_qs(user)
    entitlements = list(
        active.select_related("book").order_by("-granted_at", "-id")
    )
    if not entitlements:
        return []

    entitlements_by_book = {}
    for entitlement in entitlements:
        entitlements_by_book.setdefault(entitlement.book_id, []).append(entitlement)

    links = list(
        EntitlementAsset.objects.filter(
            entitlement__in=active,
            asset__format=DigitalAsset.Format.PDF,
        )
        .select_related("book", "asset", "entitlement")
        .order_by("-entitlement__granted_at", "entitlement_id", "asset_id")
    )

    books = {
        book_id: entries[0].book
        for book_id, entries in entitlements_by_book.items()
    }
    permitted = {}  # book_id -> {asset_id: (entitlement, asset)}
    for link in links:
        books.setdefault(link.book_id, link.book)
        book_map = permitted.setdefault(link.book_id, {})
        current = book_map.get(link.asset_id)
        if current is None or link.entitlement.granted_at > current[0].granted_at:
            book_map[link.asset_id] = (link.entitlement, link.asset)

    asset_ids = [
        asset_id for book_map in permitted.values() for asset_id in book_map
    ]
    progress_by_asset = {
        progress.asset_id: progress
        for progress in ReadingProgress.objects.filter(
            user=user, asset_id__in=asset_ids
        ).order_by("-last_read_at", "-id")
    }

    entries = []
    for book_id, book_entitlements in entitlements_by_book.items():
        asset_map = permitted.get(book_id) or {}
        if asset_map:
            progress_ids = [aid for aid in asset_map if aid in progress_by_asset]
            if progress_ids:
                chosen_id = max(
                    progress_ids,
                    key=lambda aid: (
                        progress_by_asset[aid].last_read_at,
                        progress_by_asset[aid].id,
                    ),
                )
            else:
                chosen_id = max(
                    asset_map,
                    key=lambda aid: (
                        asset_map[aid][1].is_active,
                        asset_map[aid][1].position,
                        asset_map[aid][1].created_at,
                        str(aid),
                    ),
                )
            entitlement, asset = asset_map[chosen_id]
            progress = progress_by_asset.get(chosen_id)
            asset_id = chosen_id
        else:
            # Purchased ebook whose PDF asset has not been registered yet.
            entitlement = book_entitlements[0]
            asset = None
            asset_id = None
            progress = None
        entries.append(
            {
                "book": books[book_id],
                "asset": asset,
                "asset_id": asset_id,
                "entitlement": entitlement,
                "progress": progress,
                "sort_dt": progress.last_read_at
                if progress is not None
                else entitlement.granted_at,
            }
        )

    entries.sort(key=lambda entry: entry["sort_dt"], reverse=True)
    return entries[:limit]


def continue_reading_rows(user, limit=8):
    """Latest saved progress for distinct, currently-readable books.

    Returns `(book, ReadingProgress)` pairs newest-first. A book appears once
    (its most recently read permitted asset), and retired-but-permitted assets
    keep their progress visible.
    """
    limit = max(1, min(int(limit or 8), 50))
    rows = library_entries(user, limit=200)
    results = [
        (entry["book"], entry["progress"])
        for entry in rows
        if entry["progress"] is not None
    ]
    return results[:limit]


def reader_access_summary(user, book_ids):
    """Batched summary for BookType.readerAccess.

    Returns `{book_id: {owned, can_read, can_download, has_pdf, progress_page, progress_bps}}`.
    """
    ids = [book_id for book_id in book_ids if book_id is not None]
    summary = {
        book_id: {
            "owned": False,
            "can_read": False,
            "can_download": False,
            "has_pdf": False,
            "progress_page": None,
            "progress_bps": None,
        }
        for book_id in ids
    }
    if not ids:
        return summary

    has_pdf = set(
        DigitalAsset.objects.filter(
            book_id__in=ids,
            format=DigitalAsset.Format.PDF,
            is_active=True,
        )
        .values_list("book_id", flat=True)
        .distinct()
    )
    for book_id in has_pdf:
        if book_id in summary:
            summary[book_id]["has_pdf"] = True

    active = _active_entitlements_qs(user)
    owned_ids = set(
        active.filter(book_id__in=ids)
        .values_list("book_id", flat=True)
        .distinct()
    )
    for book_id in owned_ids:
        if book_id in summary:
            summary[book_id]["owned"] = True
    links = list(
        EntitlementAsset.objects.filter(
            entitlement__in=active,
            book_id__in=ids,
            asset__format=DigitalAsset.Format.PDF,
        )
        .select_related("asset", "entitlement")
        .order_by("-entitlement__granted_at", "entitlement_id")
    )
    if not links:
        return summary

    permitted = {}  # book_id -> {asset_id: (entitlement, asset)}
    for link in links:
        book_map = permitted.setdefault(link.book_id, {})
        current = book_map.get(link.asset_id)
        if current is None or link.entitlement.granted_at > current[0].granted_at:
            book_map[link.asset_id] = (link.entitlement, link.asset)

    asset_ids = [asset_id for book_map in permitted.values() for asset_id in book_map]
    progress_by_asset = {}
    for progress in ReadingProgress.objects.filter(
        user=user, asset_id__in=asset_ids
    ).order_by("-last_read_at", "-id"):
        progress_by_asset.setdefault(progress.asset_id, progress)

    for book_id, book_map in permitted.items():
        if book_id not in summary:
            continue
        chosen_asset = None
        for asset_id in sorted(
            book_map,
            key=lambda aid: -progress_by_asset[aid].last_read_at.timestamp()
            if aid in progress_by_asset
            else 0,
        ):
            if asset_id in progress_by_asset:
                chosen_asset = book_map[asset_id][1]
                break
        if chosen_asset is None:
            chosen_asset = max(
                (pair[1] for pair in book_map.values()),
                key=lambda asset: (
                    asset.is_active,
                    asset.position,
                    asset.created_at,
                    str(asset.pk),
                ),
            )
        progress = progress_by_asset.get(chosen_asset.pk)
        summary[book_id]["can_read"] = True
        if progress is not None:
            summary[book_id]["progress_page"] = progress.locator.get("page")
            summary[book_id]["progress_bps"] = progress.progress_bps
    return summary
