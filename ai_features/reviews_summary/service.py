from __future__ import annotations

import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Sequence

from pydantic import ValidationError

from ai_features.reviews_summary.prompts import SYSTEM_PROMPT, build_user_prompt
from ai_features.reviews_summary.schemas import (
    KeywordDraft,
    KeywordSentiment,
    ReviewSummary,
    SummaryDraft,
    SummaryKeyword,
    SummaryReview,
)

logger = logging.getLogger(__name__)

AI_CACHE_TTL = 60 * 60 * 24  # 24 hours
FALLBACK_CACHE_TTL = 60 * 10  # 10 minutes; retry the LLM soon
MAX_KEYWORDS = 6
MAX_KEYWORD_LABEL_LENGTH = 48
MAX_KEYWORDS_FROM_MODEL = 8

_WORD_RE = re.compile(r"[^\W\d_]{4,}", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")

# Common English function words and generic review filler that make poor
# fallback keyword chips.
STOPWORDS = frozenset(
    """
    about above after again against almost along already also although always
    among another anyone anything around because become becomes been before
    being below between both cannot could does doing done down during each
    either enough even ever every everyone everything find found from further
    give given goes going good great have having here hers herself highly just
    keep know last least less like made make makes many more most much must
    near need never next none nothing once only onto other others ours over
    own perhaps please quite rather really review reviews same seem seems
    should similar since some someone something sometimes still such sure
    than that their theirs them themselves then there therefore these they
    thing things this those though through thus together toward under until
    upon very want well were what whatever when where whether which while
    whom whose will with within without would your yours yourself
    book books read reading reader readers title author page pages
    """.split()
)


class ReviewSummaryService:
    """Summarizes published reviews with an LLM and an extractive fallback.

    ``cache`` may be any object with ``get``/``set(key, value, ttl)`` methods
    (Django's cache adapter in production, Redis or an in-memory fake
    elsewhere). When the LLM is missing or fails, a deterministic summary is
    built from rating distribution and frequent review terms so the
    storefront still gets useful output.
    """

    def __init__(
        self,
        client: Any = None,
        cache: Any = None,
        *,
        ai_cache_ttl: int = AI_CACHE_TTL,
        fallback_cache_ttl: int = FALLBACK_CACHE_TTL,
    ) -> None:
        self.client = client
        self.cache = cache
        self.ai_cache_ttl = ai_cache_ttl
        self.fallback_cache_ttl = fallback_cache_ttl

    # ---- public API ------------------------------------------------------

    def generate_summary(
        self,
        *,
        cache_key: str,
        book_id: str,
        book_title: str,
        book_author: str = "",
        average_rating: float | None,
        total_reviews: int,
        reviews: Sequence[SummaryReview],
    ) -> ReviewSummary:
        reviews = list(reviews)
        if not reviews:
            raise ValueError("At least one review is required to build a summary")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            result = self._generate_with_ai(
                book_title=book_title,
                book_author=book_author,
                average_rating=average_rating,
                total_reviews=total_reviews,
                reviews=reviews,
            )
            self._cache_set(cache_key, result, self.ai_cache_ttl)
            return result
        except Exception as exc:  # noqa: BLE001 - graceful degradation is intentional
            logger.warning(
                "AI review summary unavailable for book %s (%s); "
                "falling back to an extractive summary",
                book_id,
                type(exc).__name__,
            )
            result = build_fallback_summary(
                reviews=reviews,
                average_rating=average_rating,
                total_reviews=total_reviews,
            )
            self._cache_set(cache_key, result, self.fallback_cache_ttl)
            return result

    # ---- AI path ---------------------------------------------------------

    def _get_client(self) -> Any:
        if self.client is not None:
            return self.client
        import ai_features.llm.client as llm_client_module

        return llm_client_module.get_llm_client()

    def _generate_with_ai(
        self,
        *,
        book_title: str,
        book_author: str,
        average_rating: float | None,
        total_reviews: int,
        reviews: Sequence[SummaryReview],
    ) -> ReviewSummary:
        client = self._get_client()
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_user_prompt(
                    book_title=book_title,
                    book_author=book_author,
                    average_rating=average_rating,
                    total_reviews=total_reviews,
                    reviews=reviews,
                ),
            },
        ]
        structured = client.generate_structured(
            messages, SummaryDraft, temperature=0.2
        )
        draft = structured.data
        summary = _clean_summary(draft.summary)
        if not summary:
            raise ValueError("The model returned an empty summary")

        keywords = _normalize_keywords(draft.keywords, reviews)
        if not keywords:
            keywords = _fallback_keywords(reviews)

        return ReviewSummary(
            summary=summary,
            keywords=keywords,
            review_count=len(reviews),
            total_reviews=total_reviews or len(reviews),
            average_rating=_rounded_rating(average_rating),
            source="ai",
            generated_at=datetime.now(timezone.utc),
        )

    # ---- cache helpers ---------------------------------------------------

    def _cache_get(self, key: str) -> ReviewSummary | None:
        if self.cache is None:
            return None
        try:
            cached = self.cache.get(key)
        except Exception:  # noqa: BLE001 - cache failures are non-fatal
            return None
        if cached is None:
            return None
        try:
            if isinstance(cached, str):
                return ReviewSummary.model_validate_json(cached)
            return ReviewSummary.model_validate(cached)
        except ValidationError:
            logger.warning("Ignoring malformed cached review summary for %s", key)
            return None

    def _cache_set(self, key: str, value: ReviewSummary, ttl: int) -> None:
        if self.cache is None:
            return
        try:
            self.cache.set(key, value.model_dump(mode="json"), ttl)
        except Exception:  # noqa: BLE001 - cache failures are non-fatal
            logger.warning("Could not cache review summary for %s", key)


# --------------------------------------------------------------------------
# Fallback summary (no LLM required)
# --------------------------------------------------------------------------


def build_fallback_summary(
    *,
    reviews: Sequence[SummaryReview],
    average_rating: float | None,
    total_reviews: int,
) -> ReviewSummary:
    reviews = list(reviews)
    total = total_reviews or len(reviews)
    rating = _rounded_rating(average_rating)
    if rating is None and reviews:
        rating = _rounded_rating(sum(r.rating for r in reviews) / len(reviews))

    keywords = _fallback_keywords(reviews)
    return ReviewSummary(
        summary=_compose_fallback_summary(
            reviews=reviews,
            average_rating=rating,
            total_reviews=total,
            keywords=keywords,
        ),
        keywords=keywords,
        review_count=len(reviews),
        total_reviews=total,
        average_rating=rating,
        source="fallback",
        generated_at=datetime.now(timezone.utc),
    )


def _fallback_keywords(reviews: Sequence[SummaryReview]) -> list[SummaryKeyword]:
    if not reviews:
        return []

    doc_freq: Counter[str] = Counter()
    score: Counter[str] = Counter()
    reviews_by_word: defaultdict[str, list[SummaryReview]] = defaultdict(list)

    for review in reviews:
        # Repeat the title so words from a review's headline rank higher.
        text = f"{review.title} {review.title} {review.body}".lower()
        words = _WORD_RE.findall(text)
        unique_words = {word for word in words if word not in STOPWORDS}
        for word in words:
            if word not in STOPWORDS:
                score[word] += 1
        for word in unique_words:
            doc_freq[word] += 1
            reviews_by_word[word].append(review)

    ranked = sorted(
        doc_freq,
        key=lambda word: (-doc_freq[word], -score[word], word),
    )[:MAX_KEYWORDS]

    keywords: list[SummaryKeyword] = []
    for word in ranked:
        supporting = reviews_by_word[word]
        ratings = [review.rating for review in supporting]
        keywords.append(
            SummaryKeyword(
                label=word,
                sentiment=_keyword_sentiment(ratings),
                mention_count=len(supporting),
                review_ids=[review.review_id for review in supporting],
            )
        )
    return keywords


def _compose_fallback_summary(
    *,
    reviews: Sequence[SummaryReview],
    average_rating: float | None,
    total_reviews: int,
    keywords: Sequence[SummaryKeyword],
) -> str:
    review_word = "review" if total_reviews == 1 else "reviews"
    parts: list[str] = []
    if average_rating is not None:
        parts.append(
            f"Readers rate this book {average_rating:.1f} out of 5 across "
            f"{total_reviews} {review_word}."
        )
    else:
        parts.append(
            f"This book has {total_reviews} published {review_word} so far."
        )

    positive = sum(1 for review in reviews if review.rating >= 4)
    negative = sum(1 for review in reviews if review.rating <= 2)
    analyzed = len(reviews)
    sample_note = " among the reviews analyzed" if total_reviews > analyzed else ""

    if positive and negative:
        parts.append(
            f"Opinions are mixed{sample_note}, with {positive} positive and "
            f"{negative} critical "
            f"{'review' if negative == 1 else 'reviews'}."
        )
    elif positive >= max(1, analyzed * 0.6):
        parts.append(f"Most readers respond positively{sample_note}.")
    elif negative >= max(1, analyzed * 0.6):
        parts.append(f"Most readers are critical{sample_note}.")
    else:
        parts.append(f"Reader reactions are balanced{sample_note}.")

    labels = [keyword.label for keyword in keywords[:3]]
    if labels:
        parts.append(f"Recurring themes include {_human_join(labels)}.")

    return " ".join(parts)


# --------------------------------------------------------------------------
# Normalization helpers
# --------------------------------------------------------------------------


def _strip_markdown(text: str) -> str:
    return (
        str(text or "")
        .replace("**", "")
        .replace("__", "")
        .replace("`", "")
    )


def _clean_summary(text: str) -> str:
    cleaned = _WHITESPACE_RE.sub(" ", _strip_markdown(text)).strip()
    cleaned = cleaned.strip("\"'*#")
    return cleaned.strip()


def _clean_keyword_label(label: str) -> str:
    cleaned = _WHITESPACE_RE.sub(" ", _strip_markdown(label)).strip()
    cleaned = cleaned.strip(" \t\"'•-")
    cleaned = cleaned.rstrip(".").strip()
    if len(cleaned) > MAX_KEYWORD_LABEL_LENGTH:
        cleaned = cleaned[:MAX_KEYWORD_LABEL_LENGTH].rstrip()
    return cleaned


def _normalize_keywords(
    drafts: Sequence[KeywordDraft], reviews: Sequence[SummaryReview]
) -> list[SummaryKeyword]:
    by_index = {review.index: review for review in reviews}
    seen_labels: set[str] = set()
    keywords: list[SummaryKeyword] = []

    for draft in drafts[:MAX_KEYWORDS_FROM_MODEL]:
        label = _clean_keyword_label(draft.label)
        key = label.casefold()
        if len(label) < 2 or key in seen_labels:
            continue

        review_ids: list[str] = []
        seen_indices: set[int] = set()
        for raw_index in draft.review_indices:
            if not isinstance(raw_index, int) or isinstance(raw_index, bool):
                continue
            if raw_index in seen_indices:
                continue
            review = by_index.get(raw_index)
            if review is None:
                continue
            seen_indices.add(raw_index)
            review_ids.append(review.review_id)

        if not review_ids:
            continue

        seen_labels.add(key)
        keywords.append(
            SummaryKeyword(
                label=label,
                sentiment=draft.sentiment,
                mention_count=len(review_ids),
                review_ids=review_ids,
            )
        )
        if len(keywords) >= MAX_KEYWORDS:
            break

    return keywords


def _keyword_sentiment(ratings: Sequence[int]) -> KeywordSentiment:
    if not ratings:
        return "neutral"
    has_positive = any(rating >= 4 for rating in ratings)
    has_negative = any(rating <= 2 for rating in ratings)
    if has_positive and has_negative:
        return "mixed"
    average = sum(ratings) / len(ratings)
    if average >= 3.5:
        return "positive"
    if average <= 2.5:
        return "negative"
    return "neutral"


def _rounded_rating(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _human_join(items: Sequence[str]) -> str:
    items = list(items)
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"
