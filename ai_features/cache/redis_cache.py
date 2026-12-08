import json
import logging
from typing import Any

from redis import Redis
from redis.exceptions import RedisError


logger = logging.getLogger(__name__)


class RedisCache:
    """Shared Redis cache utility for AI features."""

    def __init__(self, redis_url: str):
        # decode_responses=True makes Redis return strings instead of bytes.
        self.client = Redis.from_url(
            redis_url,
            decode_responses=True,
        )

    def get(self, key: str) -> Any | None:
        """Retrieve a cached value. Return None on cache miss."""

        try:
            cached_data = self.client.get(key)

            if cached_data is None:
                return None

            return json.loads(cached_data)

        except (RedisError, json.JSONDecodeError):
            # Cache failures should not prevent the AI feature from working.
            logger.exception("Failed to retrieve data from Redis.")
            return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: int,
    ) -> None:
        """Store a JSON-serializable value with an expiration time."""

        try:
            self.client.set(
                name=key,
                value=json.dumps(value, ensure_ascii=False),
                ex=ttl,
            )

        except (RedisError, TypeError, ValueError):
            # The generated result can still be returned if caching fails.
            logger.exception("Failed to store data in Redis.")

    def delete(self, key: str) -> None:
        """Delete a cached entry."""

        try:
            self.client.delete(key)

        except RedisError:
            logger.exception("Failed to delete data from Redis.")

    def close(self) -> None:
        """Close the Redis connection pool."""

        self.client.close()