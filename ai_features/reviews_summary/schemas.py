from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

KeywordSentiment = Literal["positive", "negative", "mixed", "neutral"]
SummarySource = Literal["ai", "fallback"]


class SummaryReview(BaseModel):
    """One published review handed to the summarizer."""

    index: int = Field(description="1-based position in the prompt.")
    review_id: str = Field(description="Opaque review id returned to the UI.")
    rating: int = Field(ge=1, le=5)
    title: str = ""
    body: str = ""
    verified_purchase: bool = False


class KeywordDraft(BaseModel):
    """Keyword theme proposed by the model."""

    label: str = Field(
        description=(
            "Short theme label of 1-4 words, for example 'clear explanations', "
            "'practical examples', or 'dense pacing'."
        )
    )
    sentiment: KeywordSentiment = Field(
        description=(
            "Overall tone of the reviews mentioning this theme: positive, "
            "negative, mixed, or neutral."
        )
    )
    review_indices: list[int] = Field(
        default_factory=list,
        description=(
            "1-based indices of the reviews that mention or support this theme."
        ),
    )


class SummaryDraft(BaseModel):
    """Structured output requested from the LLM."""

    summary: str = Field(
        description=(
            "A balanced 2-3 sentence summary of the reader reviews (about "
            "45-85 words) in plain text. Mention both praise and criticism "
            "when both are present."
        )
    )
    keywords: list[KeywordDraft] = Field(
        default_factory=list,
        description=(
            "3-6 recurring themes in the reviews. Each theme must be backed by "
            "at least one review index."
        ),
    )


class SummaryKeyword(BaseModel):
    """Validated keyword theme exposed to the storefront."""

    label: str
    sentiment: KeywordSentiment
    mention_count: int
    review_ids: list[str]


class ReviewSummary(BaseModel):
    """Final summary payload returned by the service and GraphQL."""

    summary: str
    keywords: list[SummaryKeyword] = Field(default_factory=list)
    review_count: int
    total_reviews: int
    average_rating: float | None = None
    source: SummarySource
    generated_at: datetime
