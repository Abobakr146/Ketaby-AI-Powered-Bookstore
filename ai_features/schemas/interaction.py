from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from ai_features.schemas.enums import InteractionType


class Interaction(BaseModel):
    """
    Represents a single user interaction with a book.
    This is a contract consumed by the recommendation engine to build
    the user's behavioral profile.
    """

    user_uuid: str
    book_id: str
    
    # Defines what the user did with the book.
    # InteractionType is an Enum, so only supported interaction types
    interaction_type: InteractionType
    
    timestamp: datetime

    rating_value: Optional[int] = Field(
        default=None,
        ge=1,
        le=5,
    )

    # This validator validates:
    #   - RATING interactions must have a rating_value.
    #   - Non-RATING interactions must not have a rating_value.
    @field_validator("rating_value")
    @classmethod
    def rating_value_matches_interaction_type(cls, v, info):
        interaction_type = info.data.get("interaction_type")

        if interaction_type == InteractionType.RATING and v is None:
            raise ValueError(
                "rating_value is required when interaction_type is RATING"
            )

        if (
            interaction_type is not None
            and interaction_type != InteractionType.RATING
            and v is not None
        ):
            raise ValueError(
                "rating_value must only be set when interaction_type is RATING"
            )

        return v

    model_config = {"frozen": True}