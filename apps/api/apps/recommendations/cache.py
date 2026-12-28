"""Django-cache adapter for the AI feature services.

The remote branches accept any cache object with ``get``, ``set(key, value,
ttl)``, and ``delete`` (their production default is Redis). Reusing Django's
configured cache keeps the integration dependency-free; a missing/slow cache
never breaks recommendations because failures are swallowed here.
"""

from __future__ import annotations

import logging
from typing import Any

from django.core.cache import caches

logger = logging.getLogger(__name__)


class DjangoCacheAdapter:
    def __init__(self, alias: str = "default", prefix: str = "ketaby:ai:"):
        self._cache = caches[alias]
        self._prefix = prefix

    def _key(self, key: str) -> str:
        return f"{self._prefix}{key}"

    def get(self, key: str) -> Any:
        try:
            return self._cache.get(self._key(key))
        except Exception as exc:  # noqa: BLE001 - cache failures are non-fatal
            logger.warning("AI cache read failed (%s)", type(exc).__name__)
            return None

    def set(self, key: str, value: Any, ttl: int) -> None:
        try:
            self._cache.set(self._key(key), value, timeout=max(1, int(ttl)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("AI cache write failed (%s)", type(exc).__name__)

    def delete(self, key: str) -> None:
        try:
            self._cache.delete(self._key(key))
        except Exception as exc:  # noqa: BLE001
            logger.warning("AI cache delete failed (%s)", type(exc).__name__)
