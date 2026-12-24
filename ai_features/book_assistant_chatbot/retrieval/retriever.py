"""Book-scoped retrieval: metadata from Postgres + top chunks from pgvector."""  # replaces ChunkStore

import logging
import ast
import json

from typing import Dict, List, Optional, Sequence, Tuple
from ai_features.book_assistant_chatbot.retrieval.content_index_reader import (
    ContentIndex,
    ContentIndexError,
)

from ai_features.book_assistant_chatbot.retrieval import database
from ai_features.book_assistant_chatbot.retrieval.database import RetrievalError
from ai_features.book_assistant_chatbot.retrieval.embeddings import (
    EmbeddingError,
    get_embedder,
)
from ai_features.book_assistant_chatbot.retrieval.retrieval_config import RetrievalConfig
from ai_features.book_assistant_chatbot.retrieval.search import rank_candidates
from ai_features.book_assistant_chatbot.retrieval.chapter_utils import (
    build_chapter_hierarchy,
    find_mentioned_chapter,
    format_chapter_outline,
)
from ai_features.book_assistant_chatbot.schemas import (
    BookChunk,
    BookInfo,
    ChapterInfo,
    ScoredChunk,
)
from ai_features.translation import translate_to_english

logger = logging.getLogger(__name__)


class BookNotFound(Exception):  # unknown book_id
    """The requested book_id is not in public.books."""


class BookRetriever:  # one instance per process
    def __init__(self, config: Optional[RetrievalConfig] = None) -> None:  # config + caches
        self.config = config or RetrievalConfig.from_env()  # tuning
        self._books: Dict[str, BookInfo] = {}  # per-process metadata cache
        self._content_index = ContentIndex()  # local, read-only chapter mapping
        self._embedder = None  # loaded on first query
        self._embedder_failed = False  # sticky flag for keyword-only mode

    def refresh(self) -> None:  # clear metadata cache after catalog changes
        self._books.clear()  # next get_book() re-queries

    @property
    def embedding_ready(self) -> bool:  # did the model load?
        return not self._embedder_failed  # False => keyword-only


    def get_book(self, book_id: str) -> BookInfo:
        key = str(book_id)

        cached = self._books.get(key)

        if cached is not None:
            return cached

        # Book metadata from features.mv_books
        row = database.fetch_book_row(key)

        if row is None:
            raise BookNotFound(f"Unknown book {book_id!r}")

        # Detailed chapter titles and page numbers from Raw_data
        raw_chapters = database.fetch_chapters(key)

        chapter_data = build_chapter_hierarchy(
            mv_row=row,
            raw_chapters=raw_chapters,
        )

        chapter_outline = [
            ChapterInfo(
                chapter_title_id=chapter.get("chapter_title_id"),
                title=chapter["title"],
                level=_to_int(chapter.get("level")),
                page_number=_to_int(chapter.get("page_number")),
           )
           for chapter in chapter_data
        ]

        book = BookInfo(
            book_id=key,
            title=str(row.get("title") or ""),
            authors=_names(row.get("authors")),
            topics=_names(row.get("topics")),
            related_subjects=_names(row.get("related_subjects")),
            description=str(row.get("description") or "").replace("\xa0", " "),
            average_rating=_to_float(row.get("avg_rating")),
            num_ratings=_to_int(row.get("num_ratings")),
            cover_url=str(row.get("cover_url") or ""),
            price=_to_float(row.get("price")),
            num_pages=_to_int(row.get("num_pages")),
            is_available=_to_bool(row.get("is_available")),
            chapter_level_1=_names(row.get("chapter_level_1")),
            chapter_level_2=_names(row.get("chapter_level_2")),
            chapter_level_3=_names(row.get("chapter_level_3")),
            chapter_outline=chapter_outline,
            chapters=[
            chapter.title
            for chapter in chapter_outline
            ],
        )

        self._books[key] = book

        return book
    

    def retrieve(
        self,
        book_id: str,
        question: str,
        *,
        top_k: Optional[int] = None,
        min_score: Optional[float] = None,
        keyword_weight: Optional[float] = None,
    ) -> List[ScoredChunk]:
        book = self.get_book(book_id)

        limit = top_k if top_k is not None else self.config.top_k
        pool = max(self.config.candidate_k, limit)

        # Translate Arabic questions before embedding search.
        search_query = translate_to_english(question)

        print("\n========== RETRIEVER DEBUG ==========")
        print(f"Question received: {question}")
        print(f"Translated search query: {search_query}")
        print("=====================================\n")

        # A chapter title narrows the semantic query but does not establish
        # an exact chapter-to-chunk relationship.
        matched_chapter = find_mentioned_chapter(
            question,
            [chapter.model_dump() for chapter in book.chapter_outline],
        )
        if matched_chapter:
            search_query = f"{search_query} {matched_chapter['title']}"

        candidates = self._candidates(
            book.book_id,
            search_query,
            pool,
        )

        print(f"\nCandidate chunks before ranking: {len(candidates)}")
        for i, (chunk, cosine) in enumerate(candidates[:10], 1):
            print(f"\nCandidate {i}")
            print(f"  Vector ID: {chunk.chunk_id}")
            print(f"  Chunk title: {chunk.chapter_path}")
            print(f"  Cosine similarity: {cosine:.4f}")
            print(f"  Text: {' '.join(chunk.text.split())[:300]}")

        ranked = rank_candidates(
            query=search_query,
            candidates=candidates,
            limit=limit,
            min_score=(
                min_score
                if min_score is not None
                else self.config.min_score
            ),
            keyword_weight=(
                keyword_weight
                if keyword_weight is not None
                else self.config.keyword_weight
            ),
        )

        print("\n========== RANKING DEBUG ==========")
        print(f"Chunks after ranking: {len(ranked)}")

        for i, item in enumerate(ranked, 1):
            print(f"{i}. score={item.score:.4f}")
            print(f"   Vector ID: {item.chunk.chunk_id}")
            print(f"   Text: {' '.join(item.chunk.text.split())[:300]}")

        print("===================================\n")

        overview = ScoredChunk(
            chunk=_metadata_chunk(book),
            score=1.0,
        )

        return [overview] + ranked

    def retrieve_chapter(
        self,
        book_id: str,
        *,
        chapter_number: Optional[int] = None,
        chapter_title: Optional[str] = None,
        limit: int = 5000,
    ) -> List[ScoredChunk]:
        """Load inferred chapter chunks through the local sidecar index."""
        book = self.get_book(book_id)
        try:
            chunk_ids = self._content_index.chunk_ids_for_chapter(
                book.book_id,
                chapter_number=chapter_number,
                chapter_title=chapter_title,
            )
        except ContentIndexError as exc:
            logger.warning("Chapter index unavailable: %s", exc)
            return []

        chunk_ids = chunk_ids[: max(0, int(limit))]
        rows = database.fetch_chunks_by_ids(book.book_id, chunk_ids)
        by_id = {str(row.get("vector_id")): row for row in rows}
        ordered_rows = [
            by_id[chunk_id]
            for chunk_id in chunk_ids
            if chunk_id in by_id
        ]
        return self._rows_to_chunks(book.book_id, ordered_rows)

    # ---- internals -------------------------------------------------------

    def _candidates(
        self,
        book_id: str,
        question: str,
        limit: int,
    ) -> List[Tuple[BookChunk, float]]:

        embedding = self._embed(question)

        if embedding is not None:
            rows = database.search_chunks(
                book_id,
                embedding,
                self.config.vector_column,
                limit,
            )
        else:
            logger.warning(
                "Embedding unavailable; using keyword-only retrieval."
            )

            rows = database.fetch_chunks(book_id, limit)

        candidates = []

        for position, row in enumerate(rows):

            chunk_text = str(row.get("chunk_text") or "").strip()

            if not chunk_text:
                continue

            chunk_title = str(row.get("chunk_title") or "").strip()

            chunk = BookChunk(
                chunk_id=str(
                    row.get("vector_id") or f"{book_id}-{position}"
                ),
                book_id=book_id,
                chunk_index=position,
                text=chunk_text,

                # chunk_title is "chunk 1", "chunk 2", etc.
                # It is NOT a chapter title.
                chapter_path="",

                embedding=None,
                is_metadata=False,
            )

            candidates.append((
                chunk,
                _to_float(row.get("similarity")) or 0.0,
            ))

        return candidates

    def _rows_to_chunks(
        self,
        book_id: str,
        rows: Sequence[Dict[str, object]],
    ) -> List[ScoredChunk]:
        """Convert ordered database rows into generation-ready chunks."""
        result: List[ScoredChunk] = []
        for position, row in enumerate(rows):
            text = str(row.get("chunk_text") or "").strip()
            if not text:
                continue

            chunk = BookChunk(
                chunk_id=str(row.get("vector_id") or f"{book_id}-{position}"),
                book_id=book_id,
                chunk_index=position,
                text=text,
                chapter_path=str(row.get("chunk_title") or "book text"),
                embedding=None,
                is_metadata=False,
            )
            result.append(
                ScoredChunk(
                    chunk=chunk,
                    score=_to_float(row.get("similarity")) or 1.0,
                )
            )
        return result

    def _embed(self, text: str) -> Optional[List[float]]:  # lazy, failure-tolerant
        if self._embedder_failed:  # previous failure
            return None  # keyword-only
        if self._embedder is None:  # first query
            try:
                self._embedder = get_embedder(self.config.embedding_model)  # load model
            except EmbeddingError as exc:  # missing package/model
                logger.warning("Query embeddings unavailable (%s); keyword search only.", exc)
                self._embedder_failed = True  # sticky
                return None  # fallback
        try:
            return self._embedder.embed(text)  # encode question
        except Exception as exc:  # runtime failure
            logger.warning("Query embedding failed (%s); keyword search only.", exc)
            self._embedder_failed = True  # sticky
            return None  # fallback


def _price_line(book: BookInfo) -> str:  # compact price line
    return f"${book.price:.2f}" if book.price is not None else ""


def _pages_line(book: BookInfo) -> str:  # compact length line
    return f"{book.num_pages} pages" if book.num_pages else ""


def _metadata_chunk(book: BookInfo) -> BookChunk:

    parts = [
        book.title,
        ", ".join(book.authors),
        ", ".join(book.topics),
        ", ".join(book.related_subjects),
        _rating_line(book),
        _price_line(book),
        _pages_line(book),
        _availability_line(book),
        book.description,
        _chapter_outline_text(book),
    ]

    text = "\n".join(
        part for part in parts if part
    ).strip()

    return BookChunk(
        chunk_id=f"{book.book_id}-meta",
        book_id=book.book_id,
        chunk_index=-1,
        text=text or f"Book {book.book_id}",
        chapter_path="Book metadata and chapter outline",
        embedding=None,
        is_metadata=True,
    )


def _to_float(value) -> Optional[float]:  # Decimal/None -> float
    if value is None:  # missing
        return None
    try:
        return float(value)  # Decimal, int, str
    except (TypeError, ValueError):  # junk
        return None
    
    
def _dedupe(items: Sequence[str]) -> List[str]:  # order-preserving unique
    seen = set()  # already-kept values
    ordered: List[str] = []  # result
    for item in items:  # input order
        if item not in seen:  # first time seen
            seen.add(item)  # remember it
            ordered.append(item)  # keep it
    return ordered  # stable, duplicate-free


def _to_int(value) -> Optional[int]:  # Decimal/None -> int
    if value is None:  # missing
        return None
    try:
        return int(value)  # Decimal, int, numeric str
    except (TypeError, ValueError):  # junk
        return None


def _rating_line(book: BookInfo) -> str:  # compact social-proof line
    if book.average_rating is None:  # nothing to say
        return ""
    line = f"rated {book.average_rating:.1f}"  # 4.2
    if book.num_ratings:  # reader count available
        line += f" by {book.num_ratings:,} readers"  # 1,203
    return line    


def _availability_line(book: BookInfo) -> str:  # "" when the MV cannot tell
    if book.is_available is None:  # optional column absent
        return ""
    return "in stock" if book.is_available else "out of stock"  # availability


def _to_bool(value) -> Optional[bool]:  # None stays None (unknown, not True)
    if value is None:
        return None
    return bool(value)


def _names(value) -> List[str]:  # MV text[] / JSON list / legacy python list string
    if value is None:
        return []
    if isinstance(value, str):  # legacy export shape
        parsed = _parse_list(value)
        if parsed is None:
            stripped = value.strip()
            return [stripped] if stripped else []
        value = parsed
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _parse_list(value: str) -> Optional[List[object]]:  # JSON first, python literal second
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, list):
        return parsed
    try:
        parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return None
    return list(parsed) if isinstance(parsed, (list, tuple)) else None


def _chapter_outline_text(book: BookInfo) -> str:
    return "\n".join(
        (
            f"Level {chapter.level}: {chapter.title}"
            + (
                f" | Page: {chapter.page_number}"
                if chapter.page_number is not None
                else ""
            )
        )
        for chapter in book.chapter_outline
    )
