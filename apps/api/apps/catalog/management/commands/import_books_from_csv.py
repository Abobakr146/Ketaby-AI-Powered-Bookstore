import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.catalog.importers import import_book_record, parse_list_value

DEFAULT_CANDIDATES = [
    Path("data/etl/books_database_csv_etl/results/books_database.csv"),
]


def default_csv_path():
    candidates = list(DEFAULT_CANDIDATES)
    repo_root = settings.BASE_DIR.parent.parent  # apps/api -> repo root
    candidates.append(
        repo_root / "data/etl/books_database_csv_etl/results/books_database.csv"
    )
    candidates.append(Path(settings.BASE_DIR) / "data/etl/books_database_csv_etl/results/books_database.csv")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def parse_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "t"}


class Command(BaseCommand):
    help = (
        "Import books from the exported Supabase CSV "
        "(data/etl/books_database_csv_etl/results/books_database.csv)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--path", default=None, help="Path to books_database.csv")
        parser.add_argument("--dry-run", action="store_true", help="Parse only; do not write.")

    def handle(self, *args, **options):
        path = Path(options["path"]) if options["path"] else default_csv_path()
        if not path.exists():
            raise CommandError(f"CSV not found: {path}")
        dry_run = options["dry_run"]

        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))

        imported = 0
        for row in rows:
            topics = parse_list_value(row.get("topics"))
            related = parse_list_value(row.get("related_subjects"))
            record = {
                "source_prefix": "supabase",
                "source_id": row.get("book_id"),
                "title": row.get("title"),
                "description": row.get("description") or "",
                "authors": parse_list_value(row.get("authors")),
                "categories": topics + related,
                "average_rating": row.get("average_rating"),
                "num_ratings": row.get("num_ratings"),
                "is_available": parse_bool(row.get("is_available", "True")),
                "extra_meta": {
                    "topics": topics,
                    "related_subjects": related,
                },
            }
            if dry_run:
                self.stdout.write(f"  [dry-run] {record['title']}")
            else:
                book = import_book_record(record)
                if book:
                    imported += 1
                    self.stdout.write(f"  {book.slug}  {book.title}")

        if dry_run:
            self.stdout.write(self.style.SUCCESS(f"Dry run: {len(rows)} row(s) parsed."))
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Imported {imported} book(s) from {path}.")
            )
