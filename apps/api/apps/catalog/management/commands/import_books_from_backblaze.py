"""Sync books, PDFs and cover URLs from the private Backblaze B2 bucket.

The bucket groups three files per book by a shared stem:
    <stem>.pdf
    <stem>_cover.jpg   (or .jpeg/.png)
    <stem>_metadata.json

B2 credentials come from B2_KEY_ID, B2_APPLICATION_KEY and B2_BUCKET_NAME in
apps/api/.env. Covers use a Django proxy URL (/api/b2/<slug>/cover/) that
redirects to a short-lived signed B2 URL. PDFs are registered as immutable
`DigitalAsset` rows (size + SHA-256 + private object key) and served only by
the protected reader delivery endpoint — no public PDF download URL is stored.

Usage:
    python manage.py import_books_from_backblaze [--dry-run]
"""

import json
import os
import re
import urllib.parse
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.backblaze import B2Client, B2Error
from apps.catalog.importers import import_book_record
from apps.catalog.models import Book
from apps.catalog.services.assets import AssetRegistrationError, register_pdf_asset


def _normalized_isbn(value):
    digits = re.sub(r"\D", "", str(value or ""))
    return digits if len(digits) >= 10 else ""


def _normalized_title(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


class Command(BaseCommand):
    help = "Import all PDF files, covers and metadata from Backblaze B2 into the catalog."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report changes without saving.")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        try:
            client = B2Client()
            file_names = client.list_file_names()
        except B2Error as exc:
            raise CommandError(str(exc)) from exc

        books_by_stem = defaultdict(dict)
        for file_name in file_names:
            stem, ext = os.path.splitext(file_name)
            ext = ext.lower()
            if ext == ".pdf":
                books_by_stem[stem]["pdf"] = file_name
            elif ext == ".json" and stem.endswith("_metadata"):
                books_by_stem[stem[: -len("_metadata")]]["json"] = file_name
            elif ext in {".jpg", ".jpeg", ".png"} and stem.endswith("_cover"):
                books_by_stem[stem[: -len("_cover")]]["cover"] = file_name

        pdf_entries = {stem: files for stem, files in books_by_stem.items() if "pdf" in files}
        self.stdout.write(
            f"B2 bucket {client.bucket_name!r}: {len(file_names)} file(s), "
            f"{len(pdf_entries)} PDF(s), "
            f"{sum('cover' in f for f in pdf_entries.values())} cover(s)."
        )

        all_books = list(Book.objects.all())
        by_cover_basename = {}
        by_isbn = defaultdict(list)
        by_title = defaultdict(list)
        for book in all_books:
            source_cover = (book.meta_data or {}).get("source_cover_url") or ""
            if source_cover:
                basename = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(source_cover).path))
                by_cover_basename[basename] = book
            isbn = _normalized_isbn(book.isbn)
            if isbn:
                by_isbn[isbn].append(book)
            title = _normalized_title(book.title)
            if title:
                by_title[title].append(book)

        matched = created = assets_created = 0
        for stem, files in sorted(pdf_entries.items()):
            metadata = {}
            if "json" in files:
                try:
                    metadata = json.loads(client.read_file(files["json"]).decode("utf-8"))
                except (B2Error, ValueError) as exc:
                    self.stderr.write(f"  Could not read metadata for {stem!r}: {exc}")

            book = self._find_book(
                files, metadata, stem, by_cover_basename, by_isbn, by_title
            )
            was_created = False
            if book is None:
                if dry_run:
                    self.stdout.write(f"  [dry-run] create {metadata.get('title') or stem}")
                    created += 1
                    continue
                book = import_book_record(
                    {
                        "source_prefix": "backblaze",
                        "source_id": stem,
                        "title": metadata.get("title") or stem,
                        "description": metadata.get("description") or "",
                        "authors": metadata.get("authors") or [],
                        "categories": list(metadata.get("topics") or [])
                        + list(metadata.get("related_subjects") or []),
                        "isbn": metadata.get("isbn_electronic") or "",
                        "publisher_name": metadata.get("publisher") or "",
                        "language_code": "en",
                        "extra_meta": {
                            "topics": metadata.get("topics") or [],
                            "related_subjects": metadata.get("related_subjects") or [],
                        },
                    }
                )
                self.stdout.write(f"  created  {book.slug}  {book.title}")
                created += 1
                was_created = True

            if dry_run:
                self.stdout.write(f"  [dry-run] update {book.slug}  {files['pdf']}")
                matched += 1
                continue

            meta = dict(book.meta_data or {})
            meta["b2_pdf_file"] = files["pdf"]
            # Legacy raw/signed URL shortcuts are intentionally not stored;
            # DigitalAsset rows are the source of truth for PDF objects.
            for stale in (
                "b2_pdf_url",
                "pdf_url",
                "b2_pdf_size_bytes",
                "b2_pdf_size_human",
            ):
                meta.pop(stale, None)
            cover = files.get("cover")
            if cover:
                meta["b2_cover_file"] = cover
                meta["b2_cover_url"] = client.raw_url(cover)
                book.cover_url = f"/api/b2/{book.slug}/cover/"
            else:
                meta.pop("b2_cover_file", None)
                meta.pop("b2_cover_url", None)
            book.meta_data = meta
            book.save()
            try:
                _asset, asset_created = register_pdf_asset(
                    book, files["pdf"], client, metadata=metadata
                )
            except (B2Error, AssetRegistrationError) as exc:
                raise CommandError(str(exc)) from exc
            if asset_created:
                assets_created += 1
            self.stdout.write(
                f"  updated  {book.slug}  {files['pdf']}"
                + ("  (asset registered)" if asset_created else "")
            )
            if not was_created:
                matched += 1

        verb = "Would sync" if dry_run else "Synced"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} {matched} matched + {created} new book(s) "
                f"({len(pdf_entries)} PDF(s) from B2, "
                f"{assets_created} new asset(s) registered)."
            )
        )

    def _find_book(self, files, metadata, stem, by_cover_basename, by_isbn, by_title):
        cover = files.get("cover")
        if cover and cover in by_cover_basename:
            return by_cover_basename[cover]
        for key in ("isbn_electronic", "isbn_hardcover", "isbn_softcover"):
            isbn = _normalized_isbn(metadata.get(key))
            if isbn and by_isbn.get(isbn):
                return by_isbn[isbn][0]
        title = _normalized_title(metadata.get("title"))
        if title and by_title.get(title):
            return by_title[title][0]
        # B2 file stems use '-' where the catalog title uses ':' (e.g.
        # "Advancements in Fluid Power Technology- Sustainability...").
        stem_title = _normalized_title(stem)
        if stem_title and by_title.get(stem_title):
            return by_title[stem_title][0]
        return None
