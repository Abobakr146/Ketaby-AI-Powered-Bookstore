# No timestamps are stored here (e.g. no purchased_at). When an event
# happened is already captured by Interaction records (interaction.py)
# — this schema only answers "what is true right now", for filtering.

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class UserBookState(BaseModel):
    """
    Current eligibility-relevant state of a book for a specific user.
    """

    user_uuid: str
    book_id: str

    in_cart: bool = False
    purchased: bool = False
    currently_reading: bool = False
    completed: bool = False
    wishlist_added: bool = False
    #wishlist_removed: bool = False
    rating: Optional[int] = Field(default=None, ge=1, le=5)

    # Reading-coach fields.
    current_page: Optional[int] = Field(default=None, ge=0)
    purchased_at: Optional[datetime] = None
    last_read_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = {"frozen": True}
    