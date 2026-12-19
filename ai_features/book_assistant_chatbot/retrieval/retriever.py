"""Book-scoped retrieval: metadata from Postgres + top chunks from pgvector."""  # replaces ChunkStore

import logging  # warnings
from typing import Dict, List, Optional, Sequence, Tuple  # typing

from ai_features.book_assistant_chatbot.retrieval import database  # SQL helpers
from ai_features.book_assistant_chatbot.retrieval.database import RetrievalError  # DB failure type
from ai_features.book_assistant_chatbot.retrieval.embeddings import EmbeddingError, get_embedder  # query model
from ai_features.book_assistant_chatbot.retrieval.retrieval_config import RetrievalConfig  # tuning
from ai_features.book_assistant_chatbot.retrieval.search import rank_candidates  # hybrid rerank
from ai_features.book_assistant_chatbot.schemas import BookChunk, BookInfo, ScoredChunk  # models

logger = logging.getLogger(__name__)  # module logger


class BookNotFound(Exception):  # unknown book_id
    """The requested book_id is not in public.books."""


class BookRetriever:  # one instance per process
    def __init__(self, config: Optional[RetrievalConfig] = None) -> None:  # config + caches
        self.config = config or RetrievalConfig.from_env()  # tuning
        self._books: Dict[str, BookInfo] = {}  # per-process metadata cache
        self._embedder = None  # loaded on first query
        self._embedder_failed = False  # sticky flag for keyword-only mode

    def refresh(self) -> None:  # clear metadata cache after catalog changes
        self._books.clear()  # next get_book() re-queries

    @property
    def embedding_ready(self) -> bool:  # did the model load?
        return not self._embedder_failed  # False => keyword-only

    def get_book(self, book_id: str) -> BookInfo:  # metadata + relations + chapters
        key = str(book_id)  # normalize
        cached = self._books.get(key)  # cache hit
        if cached is not None:  # already loaded
            return cached  # fast path

        row = database.fetch_book_row(key)  # public.books row
        if row is None:  # not in the catalog
            raise BookNotFound(f"Unknown book {book_id!r}")  # caller maps to 404

        chapters = database.fetch_chapters(key)  # full TOC, whatever levels the PDF provides
        titles = _dedupe([  # order-preserving unique; the ETL can insert duplicates
            str(item["chapter_title"])  # title text
            for item in chapters  # each TOC row
        ])

        book = BookInfo(  # build the model
            book_id=key,  # id
            title=row.get("book_name") or "",  # DB column
            authors=database.fetch_authors(key),  # joined authors
            topics=database.fetch_topics(key),  # joined topics
            related_subjects=database.fetch_related_subjects(key),  # joined subjects
            description=row.get("description") or "",  # description
            average_rating=_to_float(row.get("book_average_rating")),  # rating
            num_ratings=_to_int(row.get("num_ratings")),  # how many people rated it
            cover_url=str(row.get("cover_url") or ""),
            chapters=titles,  # outline
        )
        self._books[key] = book  # cache it
        return book  # done

    def retrieve(  # main entry point
        self,
        book_id: str,  # book whose page is open
        question: str,  # reader's question
        *,
        top_k: Optional[int] = None,  # per-call override
        min_score: Optional[float] = None,  # per-call override
        keyword_weight: Optional[float] = None,  # per-call override
    ) -> List[ScoredChunk]:  # overview first, then ranked passages
        book = self.get_book(book_id)  # metadata (raises BookNotFound)
        limit = top_k if top_k is not None else self.config.top_k  # k
        pool = max(self.config.candidate_k, limit)  # DB candidates to rerank

        candidates = self._candidates(book.book_id, question, pool)  # DB results
        ranked = rank_candidates(  # hybrid rerank
            query=question,
            candidates=candidates,
            limit=limit,
            min_score=min_score if min_score is not None else self.config.min_score,
            keyword_weight=(
                keyword_weight if keyword_weight is not None else self.config.keyword_weight
            ),
        )

        overview = ScoredChunk(chunk=_metadata_chunk(book), score=1.0)  # always-present context
        return [overview] + ranked  # overview does not consume top_k

    # ---- internals -------------------------------------------------------

    def _candidates(  # fetch + shape DB rows
        self,
        book_id: str,
        question: str,
        limit: int,
    ) -> List[Tuple[BookChunk, float]]:  # (chunk, cosine)
        embedding = self._embed(question)  # query vector or None
        if embedding is not None:  # vector search
            rows = database.search_chunks(  # book-scoped pgvector query
                book_id, embedding, self.config.vector_column, limit
            )
        else:  # model unavailable: keyword-only
            logger.warning("Embedding unavailable; using keyword-only retrieval.")  # warn
            rows = database.fetch_chunks(book_id, limit)  # text only

        candidates: List[Tuple[BookChunk, float]] = []  # accumulator
        for position, row in enumerate(rows):  # each DB row
            text = str(row.get("chunk_text") or "").strip()  # passage text
            if not text:  # empty
                continue  # skip
            chunk = BookChunk(  # build the shared model
                chunk_id=str(row.get("vector_id") or f"{book_id}-{position}"),  # stable id
                book_id=book_id,  # owner
                chunk_index=position,  # order in the candidate list
                text=text,  # passage
                chapter_path=str(row.get("chunk_title") or ""),  # citation label
                embedding=None,  # not needed after the DB computed cosine
                is_metadata=False,  # real passage
            )
            candidates.append((chunk, _to_float(row.get("similarity")) or 0.0))  # cosine
        return candidates  # ready to rerank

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


def _metadata_chunk(book: BookInfo) -> BookChunk:  # synthetic overview
    parts = [  # ordered metadata pieces
        book.title,  # title
        ", ".join(book.authors),  # authors
        ", ".join(book.topics),  # topics
        ", ".join(book.related_subjects),  # subjects
        _rating_line(book),
        book.description,  # description
        "; ".join(book.chapters[:60]),  # chapter outline (capped)
    ]
    text = " | ".join(part for part in parts if part).strip()  # join non-empty
    return BookChunk(  # overview chunk
        chunk_id=f"{book.book_id}-meta",  # id
        book_id=book.book_id,  # owner
        chunk_index=-1,  # not a DB vector
        text=text or f"Book {book.book_id}",  # never empty
        chapter_path="Book overview",  # citation label
        embedding=None,  # keyword-only by design
        is_metadata=True,  # marker used by the service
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