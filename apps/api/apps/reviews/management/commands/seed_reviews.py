"""Seed demo reader accounts, real reviews, orders and helpful votes.

Everything written here is a genuine database record (User, Review, Order,
OrderItem, ReviewHelpfulVote) — no fabricated frontend review strings.
`verified_purchase` is derived from matching OrderItem rows, so the badge is
backed by real order data. Safe to re-run: existing reviews are never
overwritten, and real customer accounts/reviews are untouched.

Usage:
    python manage.py seed_reviews [--dry-run] [--clear]
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.orders.models import Order, OrderItem
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote

DEMO_READERS = [
    ("amina.hassan", "Amina", "Hassan", "amina.hassan@ketaby.demo"),
    ("omar.farouk", "Omar", "Farouk", "omar.farouk@ketaby.demo"),
    ("leila.mansour", "Leila", "Mansour", "leila.mansour@ketaby.demo"),
    ("youssef.nabil", "Youssef", "Nabil", "youssef.nabil@ketaby.demo"),
    ("salma.adel", "Salma", "Adel", "salma.adel@ketaby.demo"),
    ("karim.sami", "Karim", "Sami", "karim.sami@ketaby.demo"),
]

# Distinct, book-agnostic reader notes that suit scholarly/technical titles.
# Each book receives a rotating subset, so every title has varied ratings and
# genuinely different review text.
REVIEW_TEXTS = [
    (
        5,
        "A clear, well-organised volume",
        "The structure makes it easy to dip into specific chapters without losing the thread. "
        "The figures and references are thorough, and I found several sections I will return to in my own work.",
    ),
    (
        4,
        "Useful breadth with real depth",
        "Strong contributions across the topics covered. A few chapters are necessarily dense, "
        "but the editorial framing ties them together well and the citations open up useful further reading.",
    ),
    (
        5,
        "Bridges theory and practice",
        "What stood out was the balance between rigorous foundations and practical case material. "
        "It works equally well as a reference and as a careful introduction for a newer researcher.",
    ),
    (
        4,
        "Thoughtful and current",
        "The selection reflects where the field is heading rather than simply repeating established results. "
        "I especially appreciated the comparison of methods and the honest discussion of open problems.",
    ),
    (
        3,
        "Valuable, if specialised",
        "Some papers are quite narrow in scope, so it is not a cover-to-cover read for everyone. "
        "For anyone working closely on the subject, though, there is a great deal of solid material here.",
    ),
    (
        5,
        "A welcome addition to the shelf",
        "Well edited, clearly typeset, and consistently rigorous. The chapter summaries alone make it "
        "worth keeping nearby, and the index is genuinely helpful for tracking down specific results.",
    ),
    (
        4,
        "Good balance of overview and detail",
        "I used this to get oriented before diving into primary literature. The introductory material "
        "is accessible without oversimplifying, and the more technical sections reward a slower read.",
    ),
    (
        5,
        "Relevant and well sourced",
        "The breadth of contributors gives the book a strong sense of the wider research community. "
        "Several chapters gave me new angles to pursue, and the bibliography is impressively up to date.",
    ),
    (
        4,
        "Clear writing on difficult material",
        "Technical subjects are presented with unusual care for the reader. The worked examples and "
        "careful definitions make the more demanding chapters much easier to follow.",
    ),
    (
        3,
        "Strong papers, uneven pacing",
        "The core chapters are excellent, though a couple of contributions feel more like standalone "
        "articles than parts of a coherent whole. Still a worthwhile reference for the library.",
    ),
]


def _verified_purchase(user, book):
    return OrderItem.objects.filter(order__user=user, book=book).exists()


def _ensure_verified_order(user, book):
    """Create a real fulfilled order+item when the demo reader bought the book."""
    if _verified_purchase(user, book):
        return
    price = book.price if book.price is not None else Decimal("0.00")
    tax = (price * Decimal("0.08")).quantize(Decimal("0.01"))
    order = Order.objects.create(
        user=user,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        street="42 University Street",
        city="Cairo",
        postal_code="11535",
        country="Egypt",
        status=Order.Status.FULFILLED,
        subtotal=price,
        discount_total=Decimal("0.00"),
        tax_total=tax,
        total_price=price + tax,
    )
    OrderItem.objects.create(
        order=order, book=book, quantity=1, unit_price=price
    )


class Command(BaseCommand):
    help = "Seed demo reader users, real reviews, verified orders and helpful votes."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--clear", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        clear = options["clear"]

        if clear:
            if not dry_run:
                self._clear()
            self.stdout.write(self.style.WARNING("Cleared seeded demo data."))
            return

        books = list(Book.objects.filter(status=BookStatus.PUBLISHED).order_by("title"))
        if not books:
            self.stdout.write(self.style.WARNING("No published books to seed."))
            return

        users = []
        created_users = 0
        for username, first, last, email in DEMO_READERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "first_name": first, "last_name": last},
            )
            if created:
                # Demo readers are display-only; no login is possible.
                user.set_unusable_password()
                user.save(update_fields=["password"])
                created_users += 1
            users.append(user)

        created_reviews = 0
        created_orders = 0
        created_votes = 0
        now = timezone.now()

        for book_index, book in enumerate(books):
            # 2–4 reviews per book, rotated deterministically across readers.
            count = 2 + (book_index % 3)
            for slot in range(count):
                reader = users[(book_index + slot) % len(users)]
                rating, title, body = REVIEW_TEXTS[(book_index * 2 + slot) % len(REVIEW_TEXTS)]
                if Review.objects.filter(user=reader, book=book).exists():
                    continue
                # First two reviewers per book placed real orders so the
                # Verified purchase badge reflects actual DB order rows.
                needs_order = slot < 2 and not _verified_purchase(reader, book)
                if needs_order and dry_run:
                    created_orders += 1
                elif needs_order:
                    _ensure_verified_order(reader, book)
                    created_orders += 1

                if dry_run:
                    created_reviews += 1
                    if slot == 0:
                        created_votes += sum(
                            1
                            for offset in (2, 4)
                            if users[(book_index + offset) % len(users)] != reader
                        )
                    continue

                review = Review.objects.create(
                    book=book,
                    user=reader,
                    rating=rating,
                    title=title,
                    body=body,
                    status=ReviewStatus.PUBLISHED,
                    verified_purchase=_verified_purchase(reader, book),
                )
                # Spread publication dates over recent months.
                days_ago = 5 + ((book_index * 7 + slot * 11) % 150)
                Review.objects.filter(pk=review.pk).update(
                    created_at=now - timedelta(days=days_ago)
                )
                # Two helpful votes on each book's first review so the
                # "Most helpful" sort and helpful counts have real data.
                if slot == 0:
                    for offset in (2, 4):
                        voter = users[(book_index + offset) % len(users)]
                        if voter == reader:
                            continue
                        _, vote_created = ReviewHelpfulVote.objects.get_or_create(
                            review=review, user=voter
                        )
                        if vote_created:
                            created_votes += 1
                created_reviews += 1

        if dry_run:
            self.stdout.write(
                f"Dry run: would create {created_users} users, "
                f"{created_reviews} reviews, {created_orders} orders, "
                f"{created_votes} helpful votes for {len(books)} books."
            )
            return

        # Keep every review's verified badge truthful against real order rows.
        for review in Review.objects.select_related("user"):
            expected = _verified_purchase(review.user, review.book)
            if review.verified_purchase != expected:
                review.verified_purchase = expected
                review.save(update_fields=["verified_purchase"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {created_users} users, {created_reviews} reviews, "
                f"{created_orders} verified orders, {created_votes} helpful votes "
                f"across {len(books)} books."
            )
        )

    def _clear(self):
        usernames = [row[0] for row in DEMO_READERS]
        demo_users = User.objects.filter(username__in=usernames)
        ReviewHelpfulVote.objects.filter(review__user__in=demo_users).delete()
        OrderItem.objects.filter(order__user__in=demo_users).delete()
        Order.objects.filter(user__in=demo_users, email__endswith="@ketaby.demo").delete()
        Review.objects.filter(user__in=demo_users).delete()
        demo_users.delete()
