"""Read the chatbot-side chapter index without touching the database."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from ai_features.book_assistant_chatbot.retrieval.content_indexer import DEFAULT_OUTPUT


class ContentIndexError(RuntimeError):
    """The local content index is missing or malformed."""


class ContentIndex:
    """Cached read-only access to the generated chapter mapping."""

    def __init__(self, path: Path | str = DEFAULT_OUTPUT) -> None:
        self.path = Path(path)
        self._data: Optional[Dict[str, Any]] = None

    def load(self) -> Dict[str, Any]:
        """Load and validate the index on first use."""
        if self._data is not None:
            return self._data
        if not self.path.exists():
            raise ContentIndexError(
                f"Content index not found at {self.path}. "
                "Run content_indexer.py first."
            )
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ContentIndexError(
                f"Could not read content index {self.path}: {exc}"
            ) from exc
        if not isinstance(data, dict) or not isinstance(data.get("books"), dict):
            raise ContentIndexError(f"Invalid content index format: {self.path}")
        self._data = data
        return data

    def refresh(self) -> None:
        """Discard the process cache so a newly generated file is visible."""
        self._data = None

    def book(self, book_id: str) -> Optional[Dict[str, Any]]:
        """Return one indexed book, or None when it has no mapping."""
        return self.load()["books"].get(str(book_id))

    def chapters(self, book_id: str) -> List[Dict[str, Any]]:
        """Return inferred chapters for a book in source order."""
        item = self.book(book_id)
        if not item:
            return []
        return list(item.get("chapters") or [])

    def find_chapter(
        self,
        book_id: str,
        *,
        chapter_number: Optional[int] = None,
        chapter_title: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Find a chapter by number or case-insensitive title."""
        candidates = self.chapters(book_id)
        if chapter_number is not None:
            numbered = [
                item
                for item in candidates
                if item.get("chapter_number") == int(chapter_number)
            ]
            if numbered:
                return numbered[0]
            ordinal = [
                item
                for item in candidates
                if item.get("chapter_ordinal") == int(chapter_number)
            ]
            if ordinal:
                return ordinal[0]

        wanted = " ".join((chapter_title or "").casefold().split())
        if wanted:
            for item in candidates:
                title = " ".join(
                    str(item.get("chapter_title") or "").casefold().split()
                )
                if title == wanted or wanted in title or title in wanted:
                    return item
        return None

    def chunk_ids_for_chapter(
        self,
        book_id: str,
        *,
        chapter_number: Optional[int] = None,
        chapter_title: Optional[str] = None,
    ) -> List[str]:
        """Return inferred chunk IDs for a chapter."""
        chapter = self.find_chapter(
            book_id,
            chapter_number=chapter_number,
            chapter_title=chapter_title,
        )
        if not chapter:
            return []
        return [
            str(chunk_id)
            for chunk_id in chapter.get("chunk_ids") or []
            if str(chunk_id)
        ]

    def chapter_for_chunk(
        self,
        book_id: str,
        chunk_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Resolve a chunk ID to its inferred chapter."""
        item = self.book(book_id)
        if not item:
            return None
        chapter_id = (item.get("chunk_to_chapter") or {}).get(str(chunk_id))
        if not chapter_id:
            return None
        return next(
            (
                chapter
                for chapter in item.get("chapters") or []
                if str(chapter.get("chapter_title_id")) == str(chapter_id)
            ),
            None,
        )

    def is_exact_page_mapping(self, book_id: str) -> bool:
        """Return whether the index claims to map page content exactly."""
        item = self.book(book_id)
        return bool(item and item.get("exact_page_mapping") is True)
