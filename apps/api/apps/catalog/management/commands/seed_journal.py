from django.core.management.base import BaseCommand

from apps.core.models import JournalArticle


class Command(BaseCommand):
    help = "Seed the Folio Journal Issue 01 article (idempotent)."

    def handle(self, *args, **options):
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
        self.stdout.write(self.style.SUCCESS("Seeded journal article: unfinished-shelf"))
