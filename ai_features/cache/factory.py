# Builds the ONE shared RedisCache instance every AI feature uses
# (personalized preview, recommendations, ...). Reading REDIS_URL in a
# single place means both features always point at the same Redis and
# are configured the same way, instead of each service inventing its
# own connection logic.
#
# The LLM client already calls load_dotenv() at import (llm/client.py),
# so the same .env is used here for consistency. If Django already
# loads the environment itself, the load_dotenv() call can be removed.

import os
from typing import Mapping, Optional

from dotenv import load_dotenv

from ai_features.cache.redis_cache import RedisCache

load_dotenv()

REDIS_URL_ENV = "REDIS_URL"


class RedisConfigError(Exception):
    """Missing or invalid Redis configuration."""


def build_redis_cache(env: Optional[Mapping[str, str]] = None) -> RedisCache:
    """
    Build a RedisCache from the REDIS_URL environment variable.

    Raises RedisConfigError when REDIS_URL is missing, so a
    misconfiguration fails loudly at startup instead of silently
    disabling caching. A caller that prefers to keep working without a
    cache can catch RedisConfigError and skip caching entirely.
    """
    source = os.environ if env is None else env
    redis_url = (source.get(REDIS_URL_ENV) or "").strip()

    if not redis_url:
        raise RedisConfigError(
            "Missing Redis setting (set the REDIS_URL environment variable)."
        )

    return RedisCache(redis_url)