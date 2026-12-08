# This file defines the User schema: the explicit profile preferences
# a user has stated, used by the Preference signal
#
# Empty lists (not None) represent a user who skipped preferences
# onboarding or simply hasn't set a given preference yet.

from typing import List, Optional

from pydantic import BaseModel, Field


class User(BaseModel):
    """
    A user's explicit, self-reported profile preferences.
    """

    user_uuid: str

    preferred_topics: List[str] = Field(default_factory=list)

    favorite_authors: List[str] = Field(default_factory=list)

    goals: List[str] = Field(default_factory=list)

    goals_embeddings: Optional[List[List[float]]] = None

    model_config = {"frozen": True}
    
    @property
    def has_any_preference(self) -> bool:
        """
        True if the user has provided at least one preference field.
        A convenience check — the actual missing-signal decision for
        scoring is made in scoring/preference.py,
        not here.
        """
        return bool(self.preferred_topics or self.favorite_authors or self.goals)