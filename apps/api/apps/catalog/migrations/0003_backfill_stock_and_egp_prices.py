# Data migration for the inventory + EGP rollout:
#
# 1. Backfill `stock` for books that predate the field (they were created with
#    the column default of 0, i.e. "out of stock"). Existing catalogue books are
#    given a positive starting stock so the storefront stays sellable; adjust
#    individual books (including 0 for out-of-stock) in Django admin.
#
# 2. Rescale the placeholder list prices from their old USD magnitude into the
#    EGP range. The importer's fallback tiers were arbitrary USD-style numbers
#    (29.99-54.99); the store currency is now EGP, so each price is multiplied
#    by 10 (299.99-549.99 EGP). This is a one-time placeholder rescale, not a
#    real FX conversion — set real prices in admin as needed. Re-imports
#    preserve existing prices, so this will not be reapplied.

from django.db import migrations

DEFAULT_STOCK = 25
PRICE_RESCALE_FACTOR = 10


def backfill_stock_and_rescale_prices(apps, schema_editor):
    Book = apps.get_model("catalog", "Book")
    from decimal import Decimal

    for book in Book.objects.all():
        changed = False
        if book.stock == 0:
            book.stock = DEFAULT_STOCK
            changed = True
        if book.price is not None:
            book.price = (book.price * PRICE_RESCALE_FACTOR).quantize(
                Decimal("0.01")
            )
            changed = True
        if changed:
            book.save(update_fields=["stock", "price", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0002_book_stock"),
    ]

    operations = [
        migrations.RunPython(
            backfill_stock_and_rescale_prices,
            migrations.RunPython.noop,
        ),
    ]
