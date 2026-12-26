import re
from typing import Any, Dict, List, Optional


def normalize_text(value: str) -> str:
    """Normalize text for simple chapter-title matching."""
    value = (value or "").lower().strip()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[^\w\s]", "", value)
    return value


def build_chapter_hierarchy(
    mv_row: Dict[str, Any],
    raw_chapters: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Combine chapter hierarchy metadata from features.mv_books
    with detailed chapter records from Raw_data.

    Raw_data remains the source for individual chapter titles
    and page numbers.
    """

    chapters = []

    for row in raw_chapters:
        title = str(row.get("chapter_title") or "").strip()

        if not title:
            continue

        chapters.append({
            "chapter_title_id": row.get("chapter_title_id"),
            "title": title,
            "level": row.get("chapter_level"),
            "page_number": row.get("page_number"),
        })

    return chapters


def find_mentioned_chapter(
    question: str,
    chapters: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Find an exact chapter-title mention in the question.

    This does not infer a chapter from semantic similarity.
    It only detects a title explicitly mentioned by the user.
    """

    normalized_question = normalize_text(question)

    if not normalized_question:
        return None

    matches = []

    for chapter in chapters:
        title = normalize_text(chapter.get("title", ""))

        if not title:
            continue

        if title in normalized_question:
            matches.append(chapter)

    if not matches:
        return None

    # Prefer the longest matching title to avoid matching
    # a parent chapter when a more specific title is present.
    return max(
        matches,
        key=lambda item: len(normalize_text(item.get("title", ""))),
    )


def format_chapter_outline(
    chapters: List[Dict[str, Any]],
) -> str:
    """Format chapter metadata for the LLM context."""

    lines = []

    for chapter in chapters:
        level = chapter.get("level")
        title = chapter.get("title", "")
        page = chapter.get("page_number")

        line = f"Level {level}: {title}"

        if page is not None:
            line += f" (page {page})"

        lines.append(line)

    return "\n".join(lines)