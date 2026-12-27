"""Backfill PDF assets and purchase entitlements for existing books/orders.

Usage:
    python manage.py backfill_pdf_reader [--dry-run] [--skip-assets]

Asset registration downloads each new PDF once to compute its SHA-256; reruns
skip already-registered objects. Entitlement grants are idempotent and only
cover signed-in pending/placed/fulfilled orders.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.backblaze import B2Client, B2Error
from apps.catalog.models import Book, DigitalAsset
from apps.catalog.services.assets import AssetRegistrationError, register_pdf_asset
from apps.library.services.entitlements import (
    activate_pending_for_order,
    grant_for_order,
)
from apps.orders.models import Order


class Command(BaseCommand):
    help = "Backfill PDF DigitalAsset rows and reader entitlements for existing data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would be created without writing anything.",
        )
        parser.add_argument(
            "--skip-assets",
            action="store_true",
            help="Only backfill entitlements from existing DigitalAsset rows.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        skip_assets = options["skip_assets"]

        assets_created = 0
        assets_missing = 0
        if not skip_assets:
            client = None
            books = Book.objects.exclude(meta_data={}).order_by("slug")
            for book in books:
                file_name = (book.meta_data or {}).get("b2_pdf_file")
                if not file_name:
                    continue
                exists = DigitalAsset.objects.filter(
                    book=book,
                    format=DigitalAsset.Format.PDF,
                    storage_key=file_name,
                ).exists()
                if exists:
                    continue
                assets_missing += 1
                if dry_run:
                    self.stdout.write(f"  [dry-run] register asset {book.slug}  {file_name}")
                    continue
                if client is None:
                    try:
                        client = B2Client()
                    except B2Error as exc:
                        raise CommandError(str(exc)) from exc
                try:
                    _asset, created = register_pdf_asset(book, file_name, client)
                except (B2Error, AssetRegistrationError) as exc:
                    raise CommandError(f"{book.slug}: {exc}") from exc
                if created:
                    assets_created += 1

        orders = (
            Order.objects.filter(
                user__isnull=False,
                status__in=(
                    Order.Status.PENDING,
                    Order.Status.PLACED,
                    Order.Status.FULFILLED,
                ),
            )
            .select_related("user")
            .order_by("pk")
        )

        entitlements_created = 0
        entitlements_activated = 0
        orders_considered = orders.count()
        if not dry_run:
            for order in orders:
                with transaction.atomic():
                    created = grant_for_order(order)
                    entitlements_created += len(created)
                    if order.status in (Order.Status.PLACED, Order.Status.FULFILLED):
                        entitlements_activated += activate_pending_for_order(order)

        verb = "Would backfill" if dry_run else "Backfilled"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} {assets_missing if dry_run else assets_created} asset(s) "
                f"({assets_missing} missing), {entitlements_created} entitlement(s) "
                f"created, {entitlements_activated} activated across "
                f"{orders_considered} signed-in order(s)."
            )
        )
