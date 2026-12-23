from typing import List, Optional

from pydantic import BaseModel, Field


class InteractionContext(BaseModel):
    interaction_type: str
    book_topics: List[str] = Field(default_factory=list)
    book_related_subjects: List[str] = Field(default_factory=list)
    book_chapters_level2: List[str] = Field(default_factory=list)
    rating_value: Optional[int] = None


class UserBookContext(BaseModel):
    book_topics: List[str] = Field(default_factory=list)
    book_related_subjects: List[str] = Field(default_factory=list)
    book_chapters_level2: List[str] = Field(default_factory=list)
    state_signals: List[str] = Field(default_factory=list)
    interactions: List[InteractionContext] = Field(default_factory=list)


class PreviewContext(BaseModel):
    preferred_topics: List[str] = Field(default_factory=list)
    favorite_authors: List[str] = Field(default_factory=list)
    goals: List[str] = Field(default_factory=list)
    books: List[UserBookContext] = Field(default_factory=list)


class PreviewRequest(BaseModel):
    language: str = "en"
    book_title: str
    book_description: str
    book_topics: List[str] = Field(default_factory=list)
    book_related_subjects: List[str] = Field(default_factory=list)
    book_chapters_level2: List[str] = Field(default_factory=list)
    reader_context: PreviewContext
