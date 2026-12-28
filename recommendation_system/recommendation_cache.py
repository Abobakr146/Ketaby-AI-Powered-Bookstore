# Cache layer for the recommendation engine.
#
# recommendation_engine.py stays a PURE function: it never reads or
# writes Redis. This file is the thin layer around it, so every caching
# rule lives in one place and can be tested with a fake RedisCache.
#
# Design decisions:
#   - One cache entry = one RecommendationResult for one
#     (user, limit, catalog version, algorithm version).
#   - Freshness is TIME-BASED only: an entry expires after
#     config.cache.ttl_hours. Interaction events do NOT invalidate the
#     list, so a user can keep seeing the same list for up to the TTL.
#     If an immediate refresh is ever needed (a "refresh" button, or
#     after onboarding), call invalidate() for that user/limit.
#   - Empty results (0 books) are NOT cached: they are usually
#     temporary (data not loaded yet), and caching them would keep an
#     empty list in front of the user for the whole TTL.
#   - A cached payload that no longer matches the current schema is
#     treated as a miss and deleted, never as an error.

import logging
from typing import Optional

from pydantic import ValidationError

from ai_features.cache.redis_cache import RedisCache
from ai_features.schemas.recommendation import RecommendationResult
from .config.recommendation_config import RecommendationConfig

logger = logging.getLogger(__name__)

# Bumped whenever the SERIALIZED SHAPE of RecommendationResult changes
# in a way that is not already covered by algorithm_version. It keeps
# old entries from being read back into a newer schema.
CACHE_SCHEMA_VERSION = "1"

# Used in the key when the caller has no catalog version yet.
NO_CATALOG_VERSION = "na"


class RecommendationCacheService:
    """
    Key/value cache for RecommendationResult objects, backed by the
    shared RedisCache.

    This is deliberately separate from the service that calls the
    engine: this class only knows how to build a key, serialize a
    result, and read it back.
    """

    def __init__(self, cache: RedisCache, config: RecommendationConfig):
        self.cache = cache
        self.config = config

        # RedisCache.set expects TTL in seconds, while the config is in
        # hours.
        self.ttl_seconds = config.cache.ttl_hours * 60 * 60

        if self.ttl_seconds <= 0:
            raise ValueError(
                "config.cache.ttl_hours must be positive, "
                f"got {config.cache.ttl_hours}"
            )

    def build_key(
        self,
        *,
        user_id: str,
        limit: int,
        catalog_version: Optional[str] = None,
    ) -> str:
        """
        Build the cache key for one user's recommendation list.

        The algorithm version is included because a config/behaviour
        change must never read results produced by an older engine.
        The catalog version is optional for now: until a real catalog
        version exists, callers pass None and "na" is used.
        """
        return (
            f"rec:{CACHE_SCHEMA_VERSION}:"
            f"{self.config.algorithm_version}:"
            f"{catalog_version or NO_CATALOG_VERSION}:"
            f"{user_id}:{limit}"
        )

    def get(
        self,
        *,
        user_id: str,
        limit: int,
        catalog_version: Optional[str] = None,
    ) -> Optional[RecommendationResult]:
        """
        Return the cached result, or None on a miss.

        Redis failures are already swallowed by RedisCache.get (they
        return None), so a broken cache can never break recommendations.
        """
        key = self.build_key(
            user_id=user_id,
            limit=limit,
            catalog_version=catalog_version,
        )

        cached_data = self.cache.get(key)
        if cached_data is None:
            return None

        try:
            return RecommendationResult.model_validate(cached_data)

        except ValidationError:
            # Usually means the schema changed while an old entry was
            # still alive. Drop it so the next request regenerates.
            logger.warning(
                "Stale recommendation cache entry for key %r; treating as a miss.",
                key,
            )
            self.cache.delete(key)
            return None

    def set(
        self,
        *,
        user_id: str,
        limit: int,
        result: RecommendationResult,
        catalog_version: Optional[str] = None,
    ) -> None:
        """
        Store a result for ttl_hours.

        Empty results are skipped on purpose (see the module docstring).
        """
        if result.is_empty:
            return

        key = self.build_key(
            user_id=user_id,
            limit=limit,
            catalog_version=catalog_version,
        )

        # mode="json" converts enums (e.g. RecommendationReasonType,
        # InteractionType) to plain strings, which is what RedisCache's
        # json.dumps expects.
        self.cache.set(
            key=key,
            value=result.model_dump(mode="json"),
            ttl=self.ttl_seconds,
        )

    def invalidate(
        self,
        *,
        user_id: str,
        limit: int,
        catalog_version: Optional[str] = None,
    ) -> None:
        """
        Delete one cached list. Useful for an explicit "refresh" action
        or after onboarding. There is intentionally no invalidate_user()
        here: deleting every limit for a user would need Redis SCAN,
        and the 24h TTL already covers the normal case.
        """
        key = self.build_key(
            user_id=user_id,
            limit=limit,
            catalog_version=catalog_version,
        )
        self.cache.delete(key)