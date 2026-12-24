# Data migration: point catalogue covers at the self-hosted copies that ship
# with the web app.
#
# The upstream Springer CDN (media.springernature.com) is unreachable from
# some networks (it rejects the requesting IP), which leaves cover images
# broken in ordinary browsers even though the URLs are valid. The cover
# files now live in apps/web/public/covers/<isbn>.jpg and are served with
# the storefront, so cover_url is rewritten to the relative
# /covers/<isbn>.jpg path. The original remote URL is preserved in
# meta_data["source_cover_url"] by the importer, and the importer keeps
# existing /covers/... values on re-import.
#
# The reverse operation reconstructs the Springer URL from the ISBN.

from django.db import migrations

SPRINGER_COVER_PREFIX = "https://media.springernature.com/w1200/springer-static/cover/book/"


def selfhost_covers(apps, schema_editor):
    Book = apps.get_model("catalog", "Book")
    for book in Book.objects.exclude(cover_url="").exclude(cover_url__isnull=True):
        if book.isbn and "springernature.com" in (book.cover_url or ""):
            book.cover_url = f"/covers/{book.isbn}.jpg"
            book.save(update_fields=["cover_url", "updated_at"])


def restore_remote_covers(apps, schema_editor):
    Book = apps.get_model("catalog", "Book")
    for book in Book.objects.exclude(cover_url="").exclude(cover_url__isnull=True):
        url = book.cover_url or ""
        if url.startswith("/covers/") and book.isbn:
            book.cover_url = f"{SPRINGER_COVER_PREFIX}{book.isbn}.jpg"[:4096]
            book.save(update_fields=["cover_url", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0003_backfill_stock_and_egp_prices"),
    ]

    operations = [
        migrations.RunPython(selfhost_covers, restore_remote_covers),
    ]
