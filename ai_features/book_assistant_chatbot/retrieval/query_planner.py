"""LLM query understanding: structured catalog plans and book-page query rewriting.

No LangChain: both classes use ai_features.llm.client (retries, JSON schema
validation, one repair attempt). They never raise on a model failure — they
degrade to a plain query so retrieval keeps working.
"""

import logging  # warnings
from typing import List, Optional, Sequence  # typing

from ai_features.book_assistant_chatbot import prompts  # message builders
from ai_features.book_assistant_chatbot.schemas import BookCard, BookQuery, ChatTurn  # models
from ai_features.llm.client import LLMClient, LLMError, get_llm_client  # shared client
from ai_features.translation import translate_to_english  # Arabic question -> English

logger = logging.getLogger(__name__)  # module logger

MAX_LIMIT = 20  # hard cap on returned cards


class LLMQueryPlanner:  # implements contracts.QueryPlanner
    def __init__(
        self,
        client: Optional[LLMClient] = None,  # injected in tests
        *,
        translator=translate_to_english,  # fallback query translation
    ) -> None:
        self._client = client  # lazy: building it reads the env
        self._translate = translator  # injected in tests

    @property
    def client(self) -> LLMClient:  # build once on first use
        if self._client is None:
            self._client = get_llm_client()  # cached per process
        return self._client

    def plan(
        self,
        *,
        question: str,
        history: Sequence[ChatTurn] = (),
        shown_books: Sequence[BookCard] = (),
        capabilities: str = "",
    ) -> BookQuery:  # never raises
        messages = prompts.plan_messages(  # system + history + human
            question=question,
            capabilities=capabilities,
            shown_books=shown_books,
            history=history,
        )
        try:
            data = self.client.generate_structured(messages, BookQuery).data  # validated
        except LLMError as exc:  # model down / refused the schema
            logger.warning("Planner failed (%s); falling back to a plain semantic query.", exc)
            return BookQuery(semantic_query=self._safe_translate(question))  # degrade
        return _clamp(data)  # keep the plan inside supported ranges

    def _safe_translate(self, question: str) -> str:  # NLLB failures must not propagate
        try:
            return self._translate(question)  # Arabic -> English
        except Exception as exc:  # model missing / offline
            logger.warning("Query translation failed (%s); using the raw question.", exc)
            return question  # raw text is better than nothing


class LLMQueryRewriter:  # implements contracts.QueryRewriter (book page)
    def __init__(self, client: Optional[LLMClient] = None) -> None:
        self._client = client  # lazy
        self._translate = translate_to_english  # fallback translation

    @property
    def client(self) -> LLMClient:  # build once on first use
        if self._client is None:
            self._client = get_llm_client()
        return self._client

    def rewrite(self, question: str, history: Sequence[ChatTurn] = ()) -> str:  # never raises
        if not history:  # nothing to resolve
            return question
        messages = prompts.rewrite_messages(question=question, history=history)  # standalone query
        try:
            text = (self.client.generate(messages).text or "").strip()  # one short answer
        except LLMError as exc:  # model down
            logger.warning("Query rewrite failed (%s); using the raw question.", exc)
            return question
        return text or question  # empty answer is useless


def _clamp(plan: BookQuery) -> BookQuery:  # keep values inside sane ranges
    updates = {}  # only the fields that need fixing
    if plan.limit is None or plan.limit < 1:
        updates["limit"] = 5  # default
    elif plan.limit > MAX_LIMIT:
        updates["limit"] = MAX_LIMIT  # cap
    if plan.min_rating is not None:
        updates["min_rating"] = min(max(float(plan.min_rating), 0.0), 5.0)  # 0..5
    if plan.min_price is not None and plan.min_price < 0:
        updates["min_price"] = None  # negative price is meaningless
    if plan.max_price is not None and plan.max_price < 0:
        updates["max_price"] = None
    for name in ("min_pages", "max_pages"):  # page counts must be positive ints
        value = getattr(plan, name)
        if value is not None and int(value) < 1:
            updates[name] = None
    if plan.min_pages is not None and plan.max_pages is not None:
        if plan.min_pages > plan.max_pages:  # swap a reversed range
            updates["min_pages"], updates["max_pages"] = plan.max_pages, plan.min_pages
    if plan.min_price is not None and plan.max_price is not None:
        if plan.min_price > plan.max_price:  # swap a reversed range
            updates["min_price"], updates["max_price"] = plan.max_price, plan.min_price
    target = (plan.target_book_id or "").strip()  # normalize
    updates["target_book_id"] = target or None  # "" -> None
    updates["semantic_query"] = (plan.semantic_query or "").strip()  # trim
    updates["unapplied_constraints"] = [  # drop blanks, keep order
        str(item).strip() for item in plan.unapplied_constraints if str(item).strip()
    ]
    return plan.model_copy(update=updates)  # new frozen-ish instance