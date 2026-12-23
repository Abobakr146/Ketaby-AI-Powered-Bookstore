"""Pydantic models: retrieval output, request, response, memory."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ChapterInfo(BaseModel):
    chapter_title_id: Optional[str] = None
    title: str
    level: Optional[int] = None
    page_number: Optional[int] = None


class BookInfo(BaseModel):  # metadata for the book whose page is open
    book_id: str  # catalog id, normalized to str
    title: str = ""  # public.books.book_name
    authors: List[str] = Field(default_factory=list)  # JOIN books_authors -> authors
    topics: List[str] = Field(default_factory=list)  # JOIN books_topics -> topics
    related_subjects: List[str] = Field(default_factory=list)  # JOIN books_related_subjects
    description: str = ""  # public.books.description
    average_rating: Optional[float] = None  # public.books.book_average_rating
    num_ratings: Optional[int] = None  # public.books.num_ratings
    cover_url: str = ""  # public.books.cover_url
    price: Optional[float] = None  # public.books.price (column added with the Django model)
    num_pages: Optional[int] = None  # public.books.num_pages
    is_available: Optional[bool] = None  # features.mv_books.is_available (None = unknown)
    chapter_outline: List[ChapterInfo] = Field(default_factory=list)
    chapters: List[str] = Field(default_factory=list)  # full outline
    chapter_level_1: List[str] = Field(default_factory=list)
    chapter_level_2: List[str] = Field(default_factory=list)
    chapter_level_3: List[str] = Field(default_factory=list)


class BookQuery(BaseModel):  # structured plan the homepage planner extracts from one question
    route: Literal["store", "policies"] = "store"  # homepage window: which retriever answers
    semantic_query: str = ""  # English topic text matched against the description representation
    target_book_id: Optional[str] = None  # an already-shown book the user refers to ("التاني")
    min_price: Optional[float] = None  # features.mv_books.price (when the MV has it)
    max_price: Optional[float] = None  # features.mv_books.price
    min_rating: Optional[float] = None  # features.mv_books.avg_rating (always present)
    min_pages: Optional[int] = None  # features.mv_books.num_pages (when the MV has it)
    max_pages: Optional[int] = None  # features.mv_books.num_pages
    available_only: bool = False  # features.mv_books.is_available (when the MV has it)
    sort_by: Literal[
        "relevance", "price_asc", "price_desc", "rating_desc", "pages_desc", "ratings_desc"
    ] = "relevance"  # ordering; unsupported values are rejected at query time
    limit: int = 5  # how many cards to return (clamped to 1..20)
    unapplied_constraints: List[str] = Field(default_factory=list)  # asked for, cannot filter yet


class ChatQueryPlan(BaseModel):
    """Normalized intent and entities for the book and homepage assistants."""

    scope: Literal["book", "homepage", "policies", "out_of_scope"] = "book"
    intent: Literal[
        "chapter_summary",
        "page_question",
        "find_chapters",
        "chapter_question",
        "book_outline",
        "book_metadata",
        "catalog_search",
        "personalized_recommendation",
        "similar_books",
        "policy_question",
        "general",
        "out_of_scope",
    ] = "general"
    chapter_number: Optional[int] = None
    chapter_title: Optional[str] = None
    page_number: Optional[int] = None
    topic: Optional[str] = None
    semantic_query: str = ""
    target_book_id: Optional[str] = None
    answer_language: str = "en"
    top_k: int = 5


class BookCard(BaseModel):  # compact book info shown as a card under a homepage answer
    #book_id: str  # catalog id as text
    title: str = ""  # features.mv_books.title
    authors: List[str] = Field(default_factory=list)  # features.mv_books.authors (text[])
    #topics: List[str] = Field(default_factory=list)  # features.mv_books.topics (text[])
    average_rating: Optional[float] = None  # features.mv_books.avg_rating
    num_ratings: Optional[int] = None  # optional column
    cover_url: str = ""  # optional column
    price: Optional[float] = None  # optional column
    num_pages: Optional[int] = None  # optional column
    #is_available: Optional[bool] = None  # optional column; None = the MV cannot tell


class BookChunk(BaseModel):  # one passage returned by retrieval
    chunk_id: str  # vector_schema.book_vectors.vector_id as text
    book_id: str  # owner book (policies reuse this with a pseudo id)
    chunk_index: int  # position in the candidate list; -1 for the overview
    text: str  # chunk_text sent to the LLM
    chapter_path: str = ""  # chunk_title used for citations
    embedding: Optional[List[float]] = None  # not carried from the DB; kept for tests/fakes
    is_metadata: bool = False  # True only for the synthetic overview chunk


class ScoredChunk(BaseModel):  # a chunk plus its relevance score
    chunk: BookChunk  # the passage
    score: float  # 0..1 hybrid score


class RetrievalContext(BaseModel):  # unified retrieval output handed to generation
    scope: Literal["book", "store", "policies"]  # which chatbot produced it
    book: Optional[BookInfo] = None  # book scope only
    books: List[BookCard] = Field(default_factory=list)  # store scope: ranked cards
    chunks: List[ScoredChunk] = Field(default_factory=list)  # passages for the prompt
    notes: List[str] = Field(default_factory=list)  # limits not applied / relaxed fallback


class ChatTurn(BaseModel):  # one message in the conversation
    role: Literal["user", "assistant"]  # only these roles are stored
    content: str  # message text


class ChatMemory(BaseModel):  # state of one conversation
    summary: str = ""  # compressed older turns
    turns: List[ChatTurn] = Field(default_factory=list)  # recent verbatim turns
    shown_books: List[BookCard] = Field(default_factory=list)  # last books shown by the homepage bot


class BookChatRequest(BaseModel):  # request body for the book-page endpoint
    book_id: str  # book being viewed; int or str accepted
    question: str = Field(min_length=1, max_length=2000)  # reject empty/huge input
    language: str = "en"  # reserved for per-language prompting

    @field_validator("book_id", mode="before")  # runs before type validation
    @classmethod
    def _book_id_to_str(cls, value):  # normalize Django ints
        return str(value)  # DB ids are integers, but we key caches with strings


class SourceRef(BaseModel):  # citation shown under the answer
    chunk_id: str  # vector_id (or policy_chunk_id)
    chapter_path: str  # chunk_title
    score: float  # relevance score
    preview: str  # short snippet


class BookChatAnswer(BaseModel):  # response body for all three chat scopes
    answer: str  # generated or fallback text
    sources: List[SourceRef] = Field(default_factory=list)  # up to 3 citations
    books: List[BookCard] = Field(default_factory=list)  # store scope: cards for the frontend
    degraded: bool = False  # True when the LLM or DB was unavailable
