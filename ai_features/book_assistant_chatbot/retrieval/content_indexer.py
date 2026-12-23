"""Build a chatbot-side chapter index from the existing database.

This module is intentionally read-only with respect to Aiven. It reads:

* raw_data.book_chapter_titles
* vector_schema.book_vectors

The current vector table does not contain chapter IDs, so chapter ownership is
inferred only when a chapter title appears in the ordered chunk text. The
result is an approximation and must not be treated as authoritative page
mapping.

Usage:

    python -m ai_features.book_assistant_chatbot.content_indexer
    python -m ai_features.book_assistant_chatbot.content_indexer --book-id 74
    python -m ai_features.book_assistant_chatbot.content_indexer --output path.json
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ai_features.db.connection import get_engine

logger = logging.getLogger(__name__)

RAW_CHAPTERS_TABLE = '"raw_data"."book_chapter_titles"'
CHUNKS_TABLE = "vector_schema.book_vectors"
DEFAULT_OUTPUT = Path(__file__).with_name("content_index.json")


def _normalize(value: Any) -> str:
    """Normalize text for tolerant chapter-heading matching."""
    text_value = str(value or "").casefold()
    text_value = re.sub(r"[\W_]+", " ", text_value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text_value).strip()


def _chunk_number(value: Any) -> Optional[int]:
    """Extract a numeric chunk number from values such as 'chunk 12'."""
    match = re.search(r"\bchunk\s*(\d+)\b", str(value or ""), re.IGNORECASE)
    return int(match.group(1)) if match else None


def _chunk_sort_key(row: Dict[str, Any]) -> tuple:
    number = _chunk_number(row.get("chunk_title"))
    if number is not None:
        return (0, number, str(row.get("vector_id") or ""))
    return (1, str(row.get("vector_id") or ""))


def _chapter_number(title: str) -> Optional[int]:
    """Extract an explicit leading chapter number, e.g. '3 Standardisation'."""
    match = re.match(r"^\s*(\d+)(?:[.\s):-]|$)", title or "")
    return int(match.group(1)) if match else None


def _read_rows(sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Execute one read-only query and return plain dictionaries."""
    try:
        with get_engine().connect() as connection:
            rows = connection.execute(text(sql), params or {}).mappings().all()
            return [dict(row) for row in rows]
    except SQLAlchemyError as exc:
        raise RuntimeError(f"Content index query failed: {exc}") from exc


def fetch_chapters(book_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Read chapter metadata from raw_data without changing it."""
    where = ""
    params: Dict[str, Any] = {}
    if book_id is not None:
        where = 'WHERE "book_id"::text = :book_id'
        params["book_id"] = str(book_id)

    return _read_rows(
        f"""
        SELECT
            "chapter_title_id"::text AS chapter_title_id,
            "book_id"::text AS book_id,
            "chapter_title" AS chapter_title,
            "chapter_level" AS chapter_level,
            "chapter_page_number" AS page_number
        FROM {RAW_CHAPTERS_TABLE}
        {where}
        ORDER BY
            "book_id",
            "chapter_page_number" NULLS LAST,
            "chapter_level",
            "chapter_title_id"
        """,
        params,
    )


def fetch_chunks(book_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Read existing chunk text and identifiers from vector_schema."""
    where = ""
    params: Dict[str, Any] = {}
    if book_id is not None:
        where = "WHERE book_id::text = :book_id"
        params["book_id"] = str(book_id)

    return _read_rows(
        f"""
        SELECT
            vector_id::text AS vector_id,
            book_id::text AS book_id,
            chunk_title,
            chunk_text
        FROM {CHUNKS_TABLE}
        {where}
        """,
        params,
    )


def _unique_chapters(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicate chapter-title records while preserving source order."""
    result: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        title = str(row.get("chapter_title") or "").strip()
        if not title:
            continue
        key = (
            str(row.get("book_id") or ""),
            str(row.get("chapter_title_id") or ""),
            _normalize(title),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result


def _find_heading_chunk(
    title: str,
    chunks: Sequence[Dict[str, Any]],
    start_at: int,
) -> Optional[int]:
    """Find the first chunk containing a chapter title after start_at."""
    normalized_title = _normalize(title)
    if len(normalized_title) < 3:
        return None

    for position in range(start_at, len(chunks)):
        chunk_text = _normalize(chunks[position].get("chunk_text"))
        if normalized_title in chunk_text:
            return position
    return None


def _build_book_index(
    book_id: str,
    chapter_rows: Sequence[Dict[str, Any]],
    chunk_rows: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Infer chapter-to-chunk ranges from ordered chunk text."""
    chapters = _unique_chapters(chapter_rows)
    chunks = sorted(
        [row for row in chunk_rows if str(row.get("chunk_text") or "").strip()],
        key=_chunk_sort_key,
    )

    found: List[Dict[str, Any]] = []
    search_start = 0
    for source in chapters:
        title = str(source.get("chapter_title") or "").strip()
        heading_position = _find_heading_chunk(title, chunks, search_start)
        if heading_position is None:
            continue

        found.append(
            {
                "chapter_title_id": str(source.get("chapter_title_id") or ""),
                "chapter_title": title,
                "chapter_number": _chapter_number(title),
                "level": source.get("chapter_level"),
                "page_start": source.get("page_number"),
                "start_position": heading_position,
                "chunk_ids": [],
            }
        )
        search_start = heading_position + 1

    top_level_ordinal = 0
    for chapter in found:
        if _is_top_level(chapter.get("level")):
            top_level_ordinal += 1
            chapter["chapter_ordinal"] = top_level_ordinal
        else:
            chapter["chapter_ordinal"] = None

    for position, chapter in enumerate(found):
        end_position = (
            found[position + 1]["start_position"]
            if position + 1 < len(found)
            else len(chunks)
        )
        selected = chunks[chapter["start_position"] : end_position]
        chapter["chunk_ids"] = [
            str(chunk.get("vector_id") or "")
            for chunk in selected
            if chunk.get("vector_id") is not None
        ]
        chapter["chunk_count"] = len(chapter["chunk_ids"])
        chapter.pop("start_position", None)

    chunk_to_chapter: Dict[str, str] = {}
    for chapter in found:
        for chunk_id in chapter["chunk_ids"]:
            chunk_to_chapter[chunk_id] = chapter["chapter_title_id"]

    return {
        "book_id": str(book_id),
        "mapping_type": "heading_inference",
        "exact_page_mapping": False,
        "chapters": found,
        "chunk_to_chapter": chunk_to_chapter,
        "unmapped_chunk_ids": [
            str(chunk.get("vector_id") or "")
            for chunk in chunks
            if str(chunk.get("vector_id") or "") not in chunk_to_chapter
        ],
    }


def _is_top_level(level: Any) -> bool:
    """Return whether a raw chapter row represents a top-level chapter."""
    try:
        return int(level) == 1
    except (TypeError, ValueError):
        return False


def build_index(book_id: Optional[str] = None) -> Dict[str, Any]:
    """Build an index for one book or every book visible to the read-only user."""
    chapter_rows = fetch_chapters(book_id)
    chunk_rows = fetch_chunks(book_id)

    book_ids = sorted(
        {
            str(row.get("book_id") or "")
            for row in chapter_rows + chunk_rows
            if str(row.get("book_id") or "")
        }
    )

    books: Dict[str, Any] = {}
    for current_book_id in book_ids:
        books[current_book_id] = _build_book_index(
            current_book_id,
            [row for row in chapter_rows if str(row.get("book_id")) == current_book_id],
            [row for row in chunk_rows if str(row.get("book_id")) == current_book_id],
        )

    return {
        "version": 1,
        "source": [
            "raw_data.book_chapter_titles",
            "vector_schema.book_vectors",
        ],
        "warning": (
            "Chapter ownership is inferred from chapter-title occurrences in "
            "ordered chunk text. Page content is not mapped."
        ),
        "books": books,
    }


def write_index(output: Path = DEFAULT_OUTPUT, book_id: Optional[str] = None) -> Path:
    """Build and write only the chatbot-side JSON artifact."""
    index = build_index(book_id)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book-id", help="Index only one book")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output JSON path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )
    output = write_index(args.output, args.book_id)
    print(f"Wrote chatbot content index to {output}")


if __name__ == "__main__":
    main()
