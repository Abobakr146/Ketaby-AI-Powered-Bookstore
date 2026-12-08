from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class Book(BaseModel):
    """
    Raw catalog data for a single book, as consumed by the
    recommendation engine's scoring pipeline.
    """

    book_id: str

    # Optional — not used in any scoring computation. Carried only so
    # the "Why Recommended" explanation step has the
    # wording material an LLM needs; scoring code should never read it.
    title: Optional[str] = None

    topics: List[str] = Field(default_factory=list)
    
    related_subjects: List[str] = Field(default_factory=list)
    
    chapters_level_2: List[str] = Field(default_factory=list)

    authors: List[str] = Field(default_factory=list)

    description: str = ""

    #target_audience: List[str] = Field(default_factory=list)

    average_rating: float = Field(ge=0, le=5)
    #num_ratings: int = Field(ge=0)

    is_available: bool = True
    
    embedding_representation: Optional[List[float]] = None

    model_config = {"frozen": True}