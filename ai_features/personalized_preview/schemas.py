from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


LANGUAGE_NAMES = {
    "en": "English",
    "ar": "Arabic",
}


def normalize_language(language: Optional[str]) -> str:
    """Normalize a language code to an app language code."""
    code = str(language or "en").strip().lower().replace("_", "-")
    if code.startswith("ar"):
        return "ar"
    if code.startswith("en"):
        return "en"
    return "en"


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
    language: Optional[str] = None
    book_title: str
    book_description: str
    book_topics: List[str] = Field(default_factory=list)
    book_related_subjects: List[str] = Field(default_factory=list)
    book_chapters_level2: List[str] = Field(default_factory=list)
    reader_context: PreviewContext

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_language(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        return normalize_language(value)
