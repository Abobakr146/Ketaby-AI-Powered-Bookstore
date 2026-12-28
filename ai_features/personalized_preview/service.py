from typing import Optional

from ai_features.cache.redis_cache import RedisCache
from ai_features.db.connection import DatabaseConfigError
from ai_features.db.loaders import DatabaseLoadError, load_users_from_db

from ai_features.personalized_preview.schemas import (
    PreviewRequest,
    normalize_language,
)
from ai_features.personalized_preview.prompts import SYSTEM_PROMPT, build_user_prompt


PREVIEW_CACHE_TTL = 60 * 60 * 24  # 24 hours
PREVIEW_PROMPT_VERSION = "v1"


def _profile_language(user_id: str) -> Optional[str]:
    """Read the reader's current preferred language from the profile."""
    try:
        users = load_users_from_db(str(user_id))
    except (DatabaseConfigError, DatabaseLoadError):
        return None

    user = next(iter(users.values()), None)
    value = getattr(user, "preferred_language", None) if user else None
    if not value:
        return None
    return normalize_language(value)


class PersonalizedPreviewService:

    def __init__(self, client, cache: RedisCache):
        self.client = client
        self.cache = cache

    def generate_preview(
        self,
        request: PreviewRequest,
        *,
        user_id: str,
        book_id: str,
    ) -> str:

        language = (
            normalize_language(request.language)
            if request.language
            else (_profile_language(user_id) or "en")
        )
        request = request.model_copy(update={"language": language})

        # Each user gets a separate preview for each book and language.
        cache_key = (
            f"preview:{PREVIEW_PROMPT_VERSION}:"
            f"{user_id}:{book_id}:{request.language}"
        )

        # Return the cached preview if it already exists.
        cached_preview = self.cache.get(cache_key)

        if cached_preview is not None:
            return cached_preview

        # Prepare the book and reader context for the LLM.
        user_prompt = build_user_prompt(request.model_dump())

        # Generate a plain text paragraph.
        response = self.client.generate(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.4,
        )

        preview = response.text.strip()

        # Cache the generated paragraph for 24 hours.
        self.cache.set(
            key=cache_key,
            value=preview,
            ttl=PREVIEW_CACHE_TTL,
        )

        return preview