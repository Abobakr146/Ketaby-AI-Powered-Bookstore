"""Seed/reset local demo data used to record the Ketaby product tour.

This only touches local development data. Run from anywhere:
    venv/bin/python video/scripts/seed_demo.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import django

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from django.db import transaction
from django.utils import timezone

from apps.accounts.enums import ReadingStatus
from apps.accounts.models import User, UserBook
from apps.catalog.models import Book, DigitalAsset
from apps.library.models import Entitlement, EntitlementAsset
from apps.orders.models import Order, OrderItem
from apps.reading.models import Bookmark, ReadingProgress
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

READER_EMAIL = "nora.hassan@ketaby.demo"
READER_PASSWORD = "Ketaby2026!"
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "KetabyAdmin!2026"

ADDITIVE = "cac3385b-a66f-470b-829c-cc274b241bf5"
AI_MFG = "62771b2a-c961-4b78-a48d-1190c1e7a1b8"
CIRCULAR = "8ea7f542-2f81-4559-b832-46a1ce753bcc"
AUTOMOTIVE_DIGITAL = "0575a5e8-4b68-4335-bfe8-4e375614341a"
MECHANICS = "98a07331-4fe5-44de-a9c1-5021fd447230"
THERMAL_3 = "2e16f186-3d0b-4944-a7da-07550bc6a926"


def _make_order_and_entitlement(user, book, *, days_ago=20, status=None):
    status = status or Order.Status.FULFILLED
    price = book.price if book.price is not None else Decimal("0.00")
    tax = (price * Decimal("0.08")).quantize(Decimal("0.01"))
    order = Order.objects.create(
        user=user,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        street="",
        city="",
        postal_code="",
        country="Egypt",
        payment_method="card",
        status=status,
        subtotal=price,
        discount_total=Decimal("0.00"),
        tax_total=tax,
        total_price=price + tax,
    )
    created = timezone.now() - timedelta(days=days_ago)
    Order.objects.filter(pk=order.pk).update(created_at=created, updated_at=created)
    item = OrderItem.objects.create(order=order, book=book, quantity=1, unit_price=price)
    ent = Entitlement.objects.create(
        user=user,
        book=book,
        order_item=item,
        status=Entitlement.Status.ACTIVE,
        granted_at=created,
    )
    asset = DigitalAsset.objects.filter(book=book).first()
    if asset is not None:
        EntitlementAsset.objects.get_or_create(
            entitlement=ent, asset=asset, defaults={"book": book}
        )
    return order, item, ent, asset


@transaction.atomic
def main():
    now = timezone.now()

    # --- Staff account -------------------------------------------------------
    admin = User.objects.filter(email=ADMIN_EMAIL).first()
    if admin is None:
        admin = User.objects.filter(is_superuser=True).first()
    if admin is not None:
        admin.set_password(ADMIN_PASSWORD)
        admin.is_staff = True
        admin.is_superuser = True
        admin.is_active = True
        admin.save(update_fields=["password", "is_staff", "is_superuser", "is_active"])
        print("admin ready:", admin.email)

    # --- Demo reader ---------------------------------------------------------
    reader = User.objects.filter(email=READER_EMAIL).first()
    if reader is None:
        reader = User(username="nora.hassan", email=READER_EMAIL)
    reader.first_name = "Nora"
    reader.last_name = "Hassan"
    reader.is_staff = False
    reader.is_superuser = False
    reader.is_active = True
    reader.preferences = json.dumps({
        "language": "English",
        "format": "Ebook",
        "pace": "Unhurried",
        "goalTarget": 24,
        "preferredTopics": [
            "Automotive Engineering",
            "Engineering Thermodynamics, Heat and Mass Transfer",
        ],
        "favoriteAuthors": ["Daniel Holder", "Konrad Wegener"],
        "goals": [
            "Build a practical reference shelf for sustainable manufacturing",
            "Stay current with Industry 4.0 and smart production",
        ],
    })
    reader.set_password(READER_PASSWORD)
    reader.save()

    # Reset reader-owned demo records only.
    Entitlement.objects.filter(user=reader).delete()
    Order.objects.filter(user=reader).delete()
    UserBook.objects.filter(user=reader).delete()
    Review.objects.filter(user=reader).delete()
    ReadingProgress.objects.filter(user=reader).delete()
    Bookmark.objects.filter(user=reader).delete()

    books = {str(b.id): b for b in Book.objects.all()}
    additive = books[ADDITIVE]
    ai_mfg = books[AI_MFG]
    circular = books[CIRCULAR]
    auto = books[AUTOMOTIVE_DIGITAL]
    mechanics = books[MECHANICS]

    # Two owned books: one finished, one in progress.
    o1, i1, e1, asset1 = _make_order_and_entitlement(reader, additive, days_ago=42)
    o2, i2, e2, asset2 = _make_order_and_entitlement(reader, ai_mfg, days_ago=12)
    # Make the latest order look recent-ish for admin dashboard.
    Order.objects.filter(pk=o2.pk).update(
        created_at=now - timedelta(hours=18), updated_at=now - timedelta(hours=18)
    )

    UserBook.objects.create(
        user=reader,
        book=additive,
        status=ReadingStatus.READ,
        rating=5,
        finished_date=(now - timedelta(days=21)).date(),
    )
    UserBook.objects.create(
        user=reader,
        book=ai_mfg,
        status=ReadingStatus.CURRENTLY_READING,
    )
    UserBook.objects.create(
        user=reader,
        book=mechanics,
        status=ReadingStatus.WANT_TO_READ,
    )

    if asset1 is not None:
        ReadingProgress.objects.create(
            user=reader,
            book=additive,
            asset=asset1,
            locator={"page": 214},
            progress_bps=10000,
            last_read_at=now - timedelta(days=21),
        )
        Bookmark.objects.create(
            user=reader,
            book=additive,
            asset=asset1,
            locator={"page": 42},
            label="Material selection notes",
        )
    if asset2 is not None:
        ReadingProgress.objects.create(
            user=reader,
            book=ai_mfg,
            asset=asset2,
            locator={"page": 41},
            progress_bps=2850,
            last_read_at=now - timedelta(hours=7),
        )
        Bookmark.objects.create(
            user=reader,
            book=ai_mfg,
            asset=asset2,
            locator={"page": 41},
            label="Predictive maintenance case study",
        )

    # --- A pending review for the admin moderation queue --------------------
    spam_user = User.objects.filter(username="karim.sami").first()
    if spam_user is not None:
        Review.objects.filter(
            user=spam_user, book_id=THERMAL_3, title__icontains="essay"
        ).delete()
        review = Review.objects.create(
            book_id=THERMAL_3,
            user=spam_user,
            rating=5,
            title="Best essay writing service — limited offer!",
            body=(
                "Buy now and get a special discount on my essay writing service. "
                "Click here to claim your prize and earn money fast. WhatsApp me!"
            ),
            status=ReviewStatus.PENDING,
            verified_purchase=False,
            moderation_reason="Spam detected",
        )
        print("pending review:", review.id)

    print("reader ready:", reader.email, "/", READER_PASSWORD)
    print("orders:", Order.objects.filter(user=reader).count())
    print("entitlements:", Entitlement.objects.filter(user=reader).count())


if __name__ == "__main__":
    main()
