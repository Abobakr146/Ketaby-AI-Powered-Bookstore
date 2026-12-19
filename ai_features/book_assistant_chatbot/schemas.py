"""Pydantic models: retrieval output, request, response, memory."""

from typing import List, Literal, Optional  

from pydantic import BaseModel, Field, field_validator


class BookInfo(BaseModel):  # metadata for the book whose page is open
    book_id: str  # catalog id, normalized to str
    title: str = ""  # public.books.book_name
    authors: List[str] = Field(default_factory=list)  # JOIN books_authors -> authors
    topics: List[str] = Field(default_factory=list)  # JOIN books_topics -> topics
    related_subjects: List[str] = Field(default_factory=list)  # JOIN books_related_subjects -> related_subjects
    description: str = ""  # public.books.description
    average_rating: Optional[float] = None  # public.books.book_average_rating
    num_ratings: Optional[int] = None  # public.books.num_ratings
    cover_url: str = ""  # public.books.cover_url
    chapters: List[str] = Field(default_factory=list)

class BookChunk(BaseModel):  # one passage returned by retrieval
    chunk_id: str  # vector_schema.book_vectors.vector_id as text
    book_id: str  # owner book
    chunk_index: int  # position in the candidate list; -1 for the overview
    text: str  # chunk_text sent to the LLM
    chapter_path: str = ""  # chunk_title used for citations
    embedding: Optional[List[float]] = None  # not carried from the DB; kept for tests/fakes
    is_metadata: bool = False  # True only for the synthetic overview chunk


class ScoredChunk(BaseModel):  # a chunk plus its relevance score
    chunk: BookChunk  # the passage
    score: float  # 0..1 hybrid score


class ChatTurn(BaseModel):  # one message in the conversation
    role: Literal["user", "assistant"]  # only these roles are stored
    content: str  # message text


class ChatMemory(BaseModel):  # state of one (user, book) conversation
    summary: str = ""  # compressed older turns
    turns: List[ChatTurn] = Field(default_factory=list)  # recent verbatim turns


class BookChatRequest(BaseModel):  # request body
    book_id: str  # book being viewed; int or str accepted
    question: str = Field(min_length=1, max_length=2000)  # reject empty/huge input
    language: str = "en"  # reserved for per-language prompting

    @field_validator("book_id", mode="before")  # runs before type validation
    @classmethod
    def _book_id_to_str(cls, value):  # normalize Django ints
        return str(value)  # DB ids are integers, but we key caches with strings


class SourceRef(BaseModel):  # citation shown under the answer
    chunk_id: str  # vector_id
    chapter_path: str  # chunk_title
    score: float  # relevance score
    preview: str  # short snippet


class BookChatAnswer(BaseModel):  # response body
    answer: str  # generated or fallback text
    sources: List[SourceRef] = Field(default_factory=list)  # up to 3 citations
    degraded: bool = False  # True when the LLM or DB was unavailable