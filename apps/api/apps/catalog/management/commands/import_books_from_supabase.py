"""Fetch books from the Supabase Postgres database into the Django catalog.

Source (Supabase, see data/etl/*_etl.py on the aliragy-patch-2 branch):
    public.books(book_id, book_name, description, book_average_rating, ...)
    public.authors(author_id, author)          via public.books_authors
    public.topics(topic_id, topic)             via public.books_topics
    public.related_subjects(id, related_subject)
                                               via public.books_related_subjects

Destination: the Django catalog tables in DATABASE_URL (SQLite locally, or
the same Supabase Postgres when DATABASE_URL points there — in that case this
command reads public.* and writes catalog_* in the same database).

Usage:
    SUPABASE_DATABASE_URL=postgresql://postgres:<password>@db.klqxfvepuhawgicowoso.supabase.co:5432/postgres \
        python manage.py import_books_from_supabase [--dry-run] [--limit N]
"""

import os
import urllib.parse
import urllib.request

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.importers import import_book_record

PLACEHOLDERS = ("[YOUR-PASSWORD]", "<password>", "YOUR-PASSWORD", "password")


def _first(columns, candidates):
    for candidate in candidates:
        if candidate in columns:
            return candidate
    return None


class Command(BaseCommand):
    help = "Import books from Supabase Postgres (public.books + relations) into the catalog."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Read only; do not write.")
        parser.add_argument("--limit", type=int, default=None, help="Limit books imported.")
        parser.add_argument("--url", default=None, help="Supabase URL (defaults to $SUPABASE_DATABASE_URL or $DATABASE_URL).")

    def handle(self, *args, **options):
        url = (
            options["url"]
            or os.environ.get("SUPABASE_DATABASE_URL")
            or os.environ.get("DATABASE_URL")
            or ""
        )
        if not url:
            raise CommandError(
                "No Supabase URL configured. Set SUPABASE_DATABASE_URL, e.g. "
                "postgresql://postgres:<password>@db.klqxfvepuhawgicowoso.supabase.co:5432/postgres"
            )
        if any(p in url for p in PLACEHOLDERS):
            raise CommandError(
                "SUPABASE_DATABASE_URL still contains a placeholder password. "
                "Replace [YOUR-PASSWORD] with the real Supabase database password "
                "(Supabase dashboard -> Project Settings -> Database)."
            )

        try:
            import psycopg
        except ImportError as exc:
            raise CommandError("psycopg is required: pip install 'psycopg[binary]'") from exc

        dry_run = options["dry_run"]
        limit = options["limit"]

        try:
            # prepare_threshold=None: server-side prepared statements collide
            # on Supabase's transaction-mode pooler (DuplicatePreparedStatement).
            conn = psycopg.connect(url, connect_timeout=15, prepare_threshold=None)
        except Exception as exc:
            # db.<ref>.supabase.co is IPv6-only; on IPv4-only networks it
            # cannot be resolved at all. Fall back to the Supabase pooler
            # (aws-0/aws-1-<region>.pooler.supabase.com:6543), discovered by
            # trying to authenticate as postgres.<ref> per region.
            pooler_url = self._discover_pooler_url(url)
            if pooler_url is None:
                # never echo the URL/password back
                raise CommandError(
                    f"Could not connect to Supabase: {type(exc).__name__}: {exc}"
                ) from exc
            self.stdout.write(
                "Direct host unreachable (IPv6-only?); using Supabase pooler instead."
            )
            try:
                conn = psycopg.connect(pooler_url, connect_timeout=15, prepare_threshold=None)
            except Exception as pooler_exc:
                raise CommandError(
                    f"Could not connect via pooler either: {type(pooler_exc).__name__}: {pooler_exc}"
                ) from pooler_exc

        with conn:
            with conn.cursor() as cur:
                records = self._fetch_records(cur, limit=limit)

        imported = 0
        for record in records:
            if dry_run:
                self.stdout.write(f"  [dry-run] {record['title']}")
                continue
            source_cover = record.get("cover_url")
            record["extra_meta"]["source_cover_url"] = source_cover
            record["cover_url"] = self._resolve_cover_url(
                source_cover, record.get("isbn")
            )
            book = import_book_record(record)
            if book:
                imported += 1
                self.stdout.write(f"  {book.slug}  {book.title}")

        if dry_run:
            self.stdout.write(self.style.SUCCESS(f"Dry run: {len(records)} book(s) found in Supabase."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Imported {imported} book(s) from Supabase."))

    _POOLER_REGIONS = [
        "us-east-1", "us-east-2", "us-west-1", "us-west-2", "ca-central-1",
        "eu-west-1", "eu-west-2", "eu-west-3", "eu-central-1", "eu-central-2",
        "eu-north-1", "ap-southeast-1", "ap-southeast-2", "ap-northeast-1",
        "ap-northeast-2", "ap-south-1", "sa-east-1", "af-south-1",
        "me-central-1", "ap-southeast-3",
    ]

    def _discover_pooler_url(self, direct_url):
        """Find the pooler host for db.<ref>.supabase.co, or None.

        Wrong-region poolers reject postgres.<ref> with ENOTFOUND, so a
        successful SELECT 1 identifies the project's region.
        """
        from urllib.parse import quote, unquote, urlparse

        import psycopg

        parsed = urlparse(direct_url)
        host = parsed.hostname or ""
        parts = host.split(".")
        if len(parts) < 4 or parts[0] != "db":
            return None
        ref = parts[1]
        password = unquote(parsed.password or "")
        for region in self._POOLER_REGIONS:
            for prefix in ("aws-0", "aws-1"):
                pooler_host = f"{prefix}-{region}.pooler.supabase.com"
                try:
                    with psycopg.connect(
                        host=pooler_host, port=6543, user=f"postgres.{ref}",
                        password=password, dbname="postgres", connect_timeout=5,
                        prepare_threshold=None,
                    ) as probe:
                        with probe.cursor() as cur:
                            cur.execute("SELECT 1")
                            cur.fetchone()
                    user = quote(f"postgres.{ref}", safe="")
                    return (
                        f"postgresql://{user}:{quote(password, safe='')}"
                        f"@{pooler_host}:6543/postgres"
                    )
                except Exception:
                    continue
        return None

    def _url_accessible(self, url, timeout=12):
        """True if a GET (range) returns 2xx — browsers will be able to load it."""
        cleaned = (url or "").strip()
        if not cleaned:
            return False
        safe = urllib.parse.quote(cleaned, safe=":/?&=#%@+,;~()-._")
        # HEAD first (fast); fall back to a ranged GET for servers that
        # reject HEAD.
        for method, headers in (
            ("HEAD", {"User-Agent": "Mozilla/5.0"}),
            ("GET", {"Range": "bytes=0-1023", "User-Agent": "Mozilla/5.0"}),
        ):
            try:
                request = urllib.request.Request(
                    safe, method=method, headers=headers
                )
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    if 200 <= response.status < 300:
                        return True
            except Exception:
                continue
        return False

    def _resolve_cover_url(self, source_cover, isbn):
        """Pick a browser-reachable cover URL.

        The Supabase cover_url points at a private Backblaze bucket (401),
        so inaccessible source URLs are skipped and the publisher's public
        cover service is tried by ISBN (these are Springer titles). Falls
        back to None so the storefront shows its generated text cover.
        """
        cache = getattr(self, "_cover_cache", None)
        if cache is None:
            cache = self._cover_cache = {}
        key = (source_cover, isbn)
        if key in cache:
            return cache[key]

        resolved = None
        if source_cover and self._url_accessible(source_cover):
            resolved = source_cover
        elif isbn:
            candidates = [isbn.strip()]
            digits = isbn.replace("-", "").strip()
            if digits and digits != candidates[0]:
                candidates.append(digits)
            for candidate in candidates:
                # w1200 = 1200x1811px cover (crisp on retina; w306 was the
                # previous low-res default).
                springer = (
                    "https://media.springernature.com/w1200/springer-static/cover/book/"
                    f"{urllib.parse.quote(candidate)}.jpg"
                )
                if self._url_accessible(springer):
                    resolved = springer
                    break
        cache[key] = resolved
        return resolved

    def _columns(self, cur, schema, table):
        cur.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            """,
            (schema, table),
        )
        return {row[0] for row in cur.fetchall()}

    def _table_exists(self, cur, schema, table):
        return bool(self._columns(cur, schema, table))

    def _relation_map(self, cur, join_table, join_book_col, join_other_col, other_table, other_id_col, other_name_col):
        """Return {book_id: [names]} for a many-to-many relation, or {} if absent."""
        if not self._table_exists(cur, "public", join_table):
            return {}
        if not self._table_exists(cur, "public", other_table):
            return {}
        join_cols = self._columns(cur, "public", join_table)
        other_cols = self._columns(cur, "public", other_table)
        book_col = _first(join_cols, [join_book_col, "book_id", "books_id", "book"])
        other_col = _first(join_cols, [join_other_col])
        other_id = _first(other_cols, [other_id_col, "id"])
        other_name = _first(other_cols, [other_name_col, "name", other_name_col])
        if not (book_col and other_col and other_id and other_name):
            return {}
        cur.execute(
            f'SELECT j."{book_col}", o."{other_name}" '
            f'FROM public."{join_table}" j JOIN public."{other_table}" o '
            f'ON o."{other_id}" = j."{other_col}"'
        )
        result = {}
        for book_id, name in cur.fetchall():
            if name:
                result.setdefault(book_id, []).append(str(name))
        return result

    def _fetch_records(self, cur, limit=None):
        if not self._table_exists(cur, "public", "books"):
            raise CommandError("Supabase table public.books not found — nothing to import.")
        cols = self._columns(cur, "public", "books")
        id_col = _first(cols, ["book_id", "id"]) or "book_id"
        title_col = _first(cols, ["book_name", "title", "name"]) or "book_name"
        desc_col = _first(cols, ["description", "desc", "summary"])
        rating_col = _first(cols, ["book_average_rating", "average_rating", "rating"])
        num_col = _first(cols, ["num_ratings", "rating_count", "ratings_count", "num_ratings_count"])
        avail_col = _first(cols, ["is_available", "available", "is_published", "published"])
        isbn_col = _first(cols, ["isbn", "isbn_electronic", "isbn13", "isbn_13"])
        cover_col = _first(cols, ["cover_url", "cover", "cover_image", "image_url"])
        price_col = _first(cols, ["price", "book_price"])
        pages_col = _first(cols, ["page_count", "pages", "num_pages", "pagecount"])
        format_col = _first(cols, ["format", "book_format"])
        lang_col = _first(cols, ["language_code", "language"])

        select = [f'"{id_col}"', f'"{title_col}"']
        for col in [desc_col, rating_col, num_col, avail_col, isbn_col, cover_col, price_col, pages_col, format_col, lang_col]:
            if col and col not in select:
                select.append(f'"{col}"')
        # Inline array columns, when present, are handled below by name.
        sql = f"SELECT {', '.join(select)} FROM public.books ORDER BY \"{id_col}\""
        if limit:
            sql += f" LIMIT {int(limit)}"
        cur.execute(sql)
        rows = cur.fetchall()
        col_names = [d.name for d in cur.description]

        authors_by_book = self._relation_map(
            cur, "books_authors", "book_id", "author_id", "authors", "author_id", "author"
        )
        topics_by_book = self._relation_map(
            cur, "books_topics", "book_id", "topic_id", "topics", "topic_id", "topic"
        )
        related_by_book = self._relation_map(
            cur, "books_related_subjects", "book_id", "related_subject_id",
            "related_subjects", "related_subject_id", "related_subject",
        )

        records = []
        for row in rows:
            data = dict(zip(col_names, row))
            book_pk = data.get(id_col)
            title = data.get(title_col)
            if not title:
                continue

            authors = list(authors_by_book.get(book_pk, []))
            if not authors and isinstance(data.get("authors"), (list, tuple)):
                authors = [str(a) for a in data["authors"] if a]

            categories = list(topics_by_book.get(book_pk, [])) + list(related_by_book.get(book_pk, []))
            if not categories and isinstance(data.get("topics"), (list, tuple)):
                categories = [str(c) for c in data["topics"] if c]

            available = data.get(avail_col) if avail_col else True
            if isinstance(available, str):
                available = available.strip().lower() in {"true", "1", "yes", "t"}

            records.append(
                {
                    "source_prefix": "supabase",
                    "source_id": book_pk,
                    "title": str(title),
                    "description": data.get(desc_col) or "",
                    "authors": authors,
                    "categories": categories,
                    "average_rating": data.get(rating_col) if rating_col else None,
                    "num_ratings": data.get(num_col) if num_col else None,
                    "is_available": available,
                    "isbn": str(data[isbn_col]) if isbn_col and data.get(isbn_col) else "",
                    "cover_url": data.get(cover_col) if cover_col else None,
                    "price": data.get(price_col) if price_col else None,
                    "page_count": data.get(pages_col) if pages_col else None,
                    "format": str(data[format_col]).lower() if format_col and data.get(format_col) else None,
                    "language_code": str(data[lang_col])[:3] if lang_col and data.get(lang_col) else "en",
                    "extra_meta": {
                        "topics": topics_by_book.get(book_pk, []),
                        "related_subjects": related_by_book.get(book_pk, []),
                    },
                }
            )
        return records
