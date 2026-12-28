import hashlib
import json
from typing import List

from ai_features.cache.redis_cache import RedisCache
from ai_features.llm.client import LLMClient, LLMError, get_llm_client
from ai_features.schemas.recommendation import RecommendationReason

from typing import List, Optional

from ai_features.db.connection import DatabaseConfigError
from ai_features.db.loaders import DatabaseLoadError, load_users_from_db

from recommendation_system.why_recommended.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_user_prompt,
    normalize_language,
)


# Only successful LLM output is cached. The deterministic fallback is
# not cached: it costs nothing to rebuild and caching it would freeze a
# degraded answer for a week.
EXPLANATION_CACHE_TTL = 7 * 24 * 60 * 60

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

class WhyRecommendedService:

    def __init__(
        self,
        client: LLMClient,
        #cache: RedisCache,
        ttl: int = EXPLANATION_CACHE_TTL,
    ) -> None:
        self.client = client
        #self.cache = cache
        self.ttl = ttl

    def explain(
        self,
        user_id: str,
        book_id: str,
        reasons: List[RecommendationReason],
        language: Optional[str] = None,
    ) -> str:
        """
        One short paragraph explaining why `book_id` was recommended to
        `user_id`, built ONLY from the structured reasons.
        """
        if not reasons:
            return ""
        language = (
            normalize_language(language)
            if language
            else (_profile_language(user_id) or "en")
        )

        key = self._cache_key(user_id, book_id, reasons, language)

        #cached = self.cache.get(key)
        #if cached:
            #return cached

        try:
            text = self.client.generate(
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(reasons, language)},
                ],
                temperature=0.4,
            ).text.strip()
        except LLMError:
            return _fallback_template(reasons, language)

        #if text:
            #self.cache.set(key=key, value=text, ttl=self.ttl)

        return text

    def _cache_key(
        self,
        user_id: str,
        book_id: str,
        reasons: List[RecommendationReason],
        language: str = "en",
    ) -> str:
        """
        Stable across processes and restarts: Python's built-in hash()
        is randomized per process, so it must never be used here.
        """
        payload = json.dumps(
            [reason.model_dump(mode="json") for reason in reasons],
            sort_keys=True,
            ensure_ascii=False,
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        language = normalize_language(language)
        return f"why:{PROMPT_VERSION}:{language}:{user_id}:{book_id}:{digest}"


def _fallback_template(
    reasons: List[RecommendationReason],
    language: str = "en",
) -> str:
    if normalize_language(language) == "ar":
        return _fallback_arabic(reasons)

    clauses: List[str] = []

    for reason in reasons:
        topics = reason.matched_topics + reason.matched_related_subjects
        if topics:
            clauses.append(f"it covers {_join(topics[:3])}")
        if reason.matched_authors:
            clauses.append(f"it is written by {_join(reason.matched_authors[:3])}")
        if reason.matched_goals:
            clauses.append(f"it supports your goal of {_join(reason.matched_goals[:2])}")
        if reason.related_book_title:
            clauses.append(f"it is similar to {reason.related_book_title}")
        if reason.rating_score is not None:
            clauses.append("other readers rate it highly")

    unique: List[str] = []
    for clause in clauses:
        if clause not in unique:
            unique.append(clause)

    if not unique:
        return "This book matches your reading profile."

    return f"We think you will enjoy this book because {_join(unique)}."


def _fallback_arabic(reasons: List[RecommendationReason]) -> str:
    clauses: List[str] = []

    for reason in reasons:
        topics = reason.matched_topics + reason.matched_related_subjects
        if topics:
            clauses.append(f"يتناول {_join(topics[:3], 'ar')}")
        if reason.matched_authors:
            clauses.append(f"وهو من تأليف {_join(reason.matched_authors[:3], 'ar')}")
        if reason.matched_goals:
            clauses.append(f"ويدعم هدفك في {_join(reason.matched_goals[:2], 'ar')}")
        if reason.related_book_title:
            clauses.append(f"وهو مشابه لكتاب {reason.related_book_title}")
        if reason.rating_score is not None:
            clauses.append("ويحظى بتقييم عالٍ من القراء")

    unique: List[str] = []
    for clause in clauses:
        if clause not in unique:
            unique.append(clause)

    if not unique:
        return "هذا الكتاب يناسب ملفك في القراءة."

    return f"نعتقد أنك ستستمتع بهذا الكتاب لأنه {_join(unique, 'ar')}."


def _join(items: List[str], language: str = "en") -> str:
    items = [item for item in items if item]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if normalize_language(language) == "ar":
        return "، ".join(items[:-1]) + " و" + items[-1]
    return ", ".join(items[:-1]) + " and " + items[-1]
