from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.catalog.demo_data import DEMO_BOOKS, DEMO_REVIEWS
from apps.catalog.importers import get_or_create_author, import_book_record
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review


class Command(BaseCommand):
    help = "Seed the six demo books from the original frontend (idempotent)."

    def handle(self, *args, **options):
        created = 0
        for demo in DEMO_BOOKS:
            author = get_or_create_author(demo["author"])
            author.about = demo["author_bio"]
            author.save(update_fields=["about"])
            book = import_book_record(
                {
                    "title": demo["title"],
                    "slug": demo["slug"],
                    "description": demo["description"],
                    "authors": [demo["author"]],
                    "categories": [demo["genre"]],
                    "isbn": demo["isbn"],
                    "price": Decimal(demo["price"]),
                    "page_count": demo["pages"],
                    "format": demo["format"],
                    "language_code": "en",
                    "language_name": demo["language"],
                    "publisher_name": demo["publisher_name"],
                    "average_rating": demo["rating"],
                    "num_ratings": demo["review_count"],
                    "is_available": True,
                    "extra_meta": {
                        "closer_look": demo["closer_look"],
                        "shelf_label": demo["shelf_label"],
                        "mood_id": demo["mood_id"],
                        "card_bg": demo["card_bg"],
                        "cover_bg": demo["cover_bg"],
                        "publisher_year": demo["publisher_year"],
                        "finished_date": demo["finished_date"],
                    },
                }
            )
            created += 1
            self.stdout.write(f"  {book.slug}  {book.title}")

        # Sample published reviews on the first demo book.
        User = get_user_model()
        demo_user, _ = User.objects.get_or_create(
            username="demo-reader",
            defaults={"email": "reader@ketaby.local", "first_name": "Alex", "last_name": "Morgan"},
        )
        from apps.catalog.models import Book

        book = Book.objects.filter(slug=DEMO_BOOKS[0]["slug"]).first()
        if book:
            for review_data in DEMO_REVIEWS:
                exists = Review.objects.filter(
                    book=book, user=demo_user, title=review_data["author"]
                ).exists()
                if not exists:
                    Review.objects.create(
                        book=book,
                        user=demo_user,
                        rating=review_data["rating"],
                        title=review_data["author"],
                        body=review_data["quote"],
                        status=ReviewStatus.PUBLISHED,
                    )

        # Journal Issue 01 (the editorial previously hard-coded in the frontend).
        from apps.core.models import JournalArticle

        JournalArticle.objects.update_or_create(
            slug="unfinished-shelf",
            defaults={
                "title": "In praise of the unfinished shelf",
                "issue_label": "THE FOLIO JOURNAL / ISSUE 01",
                "headline": "In praise of the unfinished shelf.",
                "dek": (
                    "Why the books we haven't read yet are a beautiful reminder "
                    "of everything still waiting to be discovered."
                ),
                "body": (
                    "We often treat unread books on our nightstand as quiet "
                    "obligations. Yet every spine waiting its turn is an "
                    "invitation for a future version of you—a map of "
                    "possibility rather than a to-do list."
                ),
                "quote": "A bookshelf is not a to-do list. It is a map of possibility.",
                "quote_attribution": "A NOTE FROM OUR EDITORS",
                "is_published": True,
            },
        )
        self.stdout.write("  journal: unfinished-shelf (Issue 01)")

        self.stdout.write(self.style.SUCCESS(f"Seeded {created} demo books."))
