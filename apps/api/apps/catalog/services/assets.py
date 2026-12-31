"""Register immutable PDF asset rows from private B2 objects."""

import hashlib
import os

from django.db import transaction
from django.db.models import Max

from apps.catalog.models import DigitalAsset

CHUNK_SIZE = 64 * 1024


class AssetRegistrationError(Exception):
    pass


def stream_size_and_sha256(client, file_name):
    digest = hashlib.sha256()
    size = 0
    with client.open_download(file_name) as response:
        while True:
            chunk = response.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    if size <= 0:
        raise AssetRegistrationError(f"PDF object {file_name!r} is empty.")
    return size, digest.hexdigest()


def register_pdf_asset(book, file_name, client, *, metadata=None):
    """Create (or reuse) an immutable `DigitalAsset` for `book` + B2 object.

    Returns `(asset, created)`. If the book previously pointed at a different
    active PDF object, that asset is retired (existing entitlement links keep
    working); the new file becomes the active asset for future purchases.
    """
    bucket = client.bucket_name
    existing = DigitalAsset.objects.filter(
        storage_bucket=bucket, storage_key=file_name
    ).first()
    if existing is not None:
        if existing.book_id != book.pk:
            raise AssetRegistrationError(
                f"B2 object {file_name!r} is already registered to another book."
            )
        meta_size = (metadata or {}).get("pdf_size_bytes")
        if meta_size is not None:
            try:
                if int(meta_size) != existing.size_bytes:
                    raise AssetRegistrationError(
                        f"B2 object {file_name!r} size differs from the registered asset."
                    )
            except (TypeError, ValueError):
                pass
        return existing, False

    size, sha256 = stream_size_and_sha256(client, file_name)
    meta_size = (metadata or {}).get("pdf_size_bytes")
    if meta_size is not None:
        try:
            if int(meta_size) != size:
                raise AssetRegistrationError(
                    f"B2 object {file_name!r} size does not match its metadata "
                    f"({size} bytes vs {meta_size})."
                )
        except (TypeError, ValueError):
            pass

    version_label = (
        str((metadata or {}).get("pdf_version") or "").strip()[:64]
        or f"pdf-{sha256[:12]}"
    )

    with transaction.atomic():
        DigitalAsset.objects.filter(
            book=book, format=DigitalAsset.Format.PDF, is_active=True
        ).update(is_active=False)
        max_position = (
            DigitalAsset.objects.filter(book=book).aggregate(value=Max("position"))[
                "value"
            ]
            or 0
        )
        asset = DigitalAsset.objects.create(
            book=book,
            storage_bucket=bucket,
            storage_key=file_name,
            file_name=os.path.basename(file_name) or file_name,
            format=DigitalAsset.Format.PDF,
            mime_type="application/pdf",
            size_bytes=size,
            sha256=sha256,
            version_label=version_label,
            is_active=True,
            position=max_position + 1,
        )
        # Purchases made before the file existed still belong in the library:
        # attach the newly registered file to those unlinked entitlements.
        from apps.library.services.entitlements import (
            link_asset_to_unlinked_entitlements,
        )

        link_asset_to_unlinked_entitlements(asset)
    return asset, True
