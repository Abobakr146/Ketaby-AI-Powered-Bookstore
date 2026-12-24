"""Shared book importer used by the Supabase, CSV and demo-seed commands.

A *record* is a plain dict::

    {
        "title": str, "description": str, "authors": [str],
        "categories": [str], "source_id": str, "source_prefix": "supabase",
        "slug": str (optional), "isbn": str (optional),
        "average_rating": float, "num_ratings": int,
        "is_available": bool, "price": Decimal|None,
        "page_count": int|None, "format": str,
        "publisher_name": str, "language_code": "en",
        "extra_meta": {...},
    }

Imports are idempotent: a record with a source_id is matched by its
deterministic slug (``<source_prefix>-<source_id>``) and updated in place.
"""

import ast
import hashlib
from decimal import Decimal

from django.utils.text import slugify

from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Category, Publisher
from apps.core.models import Language

# Source catalogues (Supabase) have no price column. Books without an
# explicit price get a stable, plausible list price derived from their slug
# so the storefront and checkout always have a price to work with. Prices are
# in EGP (the store currency); see migration 0003 for the one-time rescale of
# the older USD-magnitude placeholders. Re-imports preserve any price already
# stored on the book.
FALLBACK_PRICE_TIERS = (
    Decimal("299.99"),
    Decimal("349.99"),
    Decimal("399.99"),
    Decimal("449.99"),
    Decimal("499.99"),
    Decimal("549.99"),
)

# Units granted to a newly imported book that has no explicit stock. Existing
# books keep whatever stock they have (orders deplete it; admin adjusts it).
DEFAULT_STOCK = 25


def default_price_for(identifier):
    digest = hashlib.sha256(str(identifier or "book").encode("utf-8")).digest()
    return FALLBACK_PRICE_TIERS[digest[0] % len(FALLBACK_PRICE_TIERS)]


def parse_list_value(value):
    """Parse '[\'a\', \'b\']' strings (CSV export) or pass lists through."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        try:
            parsed = ast.literal_eval(text)
        except (SyntaxError, ValueError):
            return [text]
        if isinstance(parsed, (list, tuple)):
            return [str(v).strip() for v in parsed if str(v).strip()]
        return [str(parsed)]
    return [str(value)]


def get_or_create_author(name):
    author, _ = Author.objects.get_or_create(name=name)
    return author


def get_or_create_category(name):
    slug = slugify(name)[:200]
    category, _ = Category.objects.get_or_create(slug=slug, defaults={"name": name})
    return category


def get_or_create_publisher(name):
    if not name:
        return None
    publisher, _ = Publisher.objects.get_or_create(name=name)
    return publisher


def get_language(code="en", name="English"):
    code = (code or "en")[:3]
    language, _ = Language.objects.get_or_create(code=code, defaults={"name": name})
    return language


def import_book_record(record):
    title = (record.get("title") or "").strip()
    if not title:
        return None

    source_prefix = record.get("source_prefix") or "import"
    source_id = record.get("source_id")
    slug = record.get("slug")
    if not slug and source_id is not None:
        slug = slugify(f"{source_prefix}-{source_id}")[:255]

    book = None
    if slug:
        book = Book.objects.filter(slug=slug).first()
    is_new = book is None
    if book is None:
        book = Book(slug=slug or "")

    book.title = title
    book.description = record.get("description") or ""
    book.isbn = (record.get("isbn") or "")[:32]
    if not book.isbn and source_id is not None:
        book.isbn = f"{source_prefix.upper()}{source_id}"[:32]
    book.publisher = get_or_create_publisher(record.get("publisher_name") or "")
    book.language = get_language(
        record.get("language_code") or "en", record.get("language_name") or "English"
    )
    if record.get("price") is not None:
        book.price = record["price"]
    elif book.price is None:
        book.price = default_price_for(slug or title)
    if is_new and book.stock == 0:
        # New books start with a usable stock level; existing books keep
        # whatever they have (orders deplete it, admin adjusts it).
        book.stock = record.get("stock", DEFAULT_STOCK)
    if record.get("page_count"):
        book.page_count = record["page_count"]
    if record.get("format"):
        book.format = record["format"]
    book.status = (
        BookStatus.DRAFT
        if record.get("is_available") is False
        else BookStatus.PUBLISHED
    )
    if record.get("cover_url"):
        incoming = str(record["cover_url"])[:4096]
        # Keep self-hosted covers (/covers/...): the upstream CDN is
        # unreachable from some networks, so once a book has a local
        # cover we don't point it back at the remote URL. The original
        # source URL stays in meta_data["source_cover_url"].
        if not (book.cover_url or "").startswith("/covers/"):
            book.cover_url = incoming

    meta = dict(book.meta_data or {})
    if source_id is not None:
        meta["source_id"] = str(source_id)
        meta["source_prefix"] = source_prefix
    if record.get("average_rating") is not None:
        try:
            meta["source_average_rating"] = float(record["average_rating"])
        except (TypeError, ValueError):
            pass
    if record.get("num_ratings") is not None:
        try:
            meta["source_num_ratings"] = int(record["num_ratings"])
        except (TypeError, ValueError):
            pass
    meta.update(record.get("extra_meta") or {})
    book.meta_data = meta
    book.save()

    authors = [get_or_create_author(name) for name in parse_list_value(record.get("authors"))]
    if authors:
        book.author.set(authors)

    categories = [
        get_or_create_category(name)
        for name in parse_list_value(record.get("categories"))
    ]
    if categories:
        book.category.set(categories)

    return book
