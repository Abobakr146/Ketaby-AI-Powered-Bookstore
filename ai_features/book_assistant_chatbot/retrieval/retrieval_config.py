"""Retrieval settings, read from environment variables."""

import os  # read env
from dataclasses import dataclass  # immutable config
from pathlib import Path  # locate .env files deterministically
from typing import Mapping, Optional  # typing

from dotenv import load_dotenv  # load DATABASE_URL + CHATBOT_* settings

from ai_features.book_assistant_chatbot.retrieval.embeddings import resolve_model  # validate model + column

# Explicit env loading: ai_features/.env holds DATABASE_URL and all CHATBOT_* values.
_AI_FEATURES_DIR = Path(__file__).resolve().parents[2]  # .../ai_features
load_dotenv(_AI_FEATURES_DIR / ".env")  # primary: ai_features/.env
load_dotenv(_AI_FEATURES_DIR.parent / ".env")  # optional repo-root overrides

DEFAULT_EMBEDDING_MODEL = "all-MiniLM-L6-v2"  # matches embedding_minilm


@dataclass(frozen=True)  # immutable so requests cannot mutate shared config
class RetrievalConfig:
    embedding_model: str = DEFAULT_EMBEDDING_MODEL  # query model
    vector_column: Optional[str] = None  # resolved from the model unless overridden
    top_k: int = 5  # real passages returned (book / policies)
    min_score: float = 0.25  # drop weak matches
    keyword_weight: float = 0.3  # 0 = vector only, 1 = keyword only
    candidate_k: int = 20  # DB candidates fetched before hybrid rerank
    max_context_chars: int = 6000  # passage budget for the prompt

    # ---- homepage (store) scope ----
    store_books: int = 5  # default number of cards when the planner sets no limit
    store_min_similarity: float = 0.25  # cosine floor for description-representation matches

    def __post_init__(self) -> None:  # validation + column resolution
        spec = resolve_model(self.embedding_model)  # raises ValueError if unknown
        if not self.vector_column:  # no explicit override
            object.__setattr__(self, "vector_column", spec.vector_column)  # frozen-safe write
        if self.vector_column not in (spec.vector_column,):  # guard against mismatched model/column
            raise ValueError(
                f"CHATBOT_VECTOR_COLUMN {self.vector_column!r} does not match "
                f"{self.embedding_model!r} (expected {spec.vector_column!r})"
            )
        if self.top_k < 1:  # need at least one passage
            raise ValueError("CHATBOT_TOP_K must be an integer >= 1")
        if self.candidate_k < self.top_k:  # rerank pool must cover the result set
            raise ValueError("CHATBOT_CANDIDATE_K must be >= CHATBOT_TOP_K")
        if not 0.0 <= self.min_score <= 1.0:  # score range
            raise ValueError("CHATBOT_MIN_SCORE must be between 0 and 1")
        if not 0.0 <= self.keyword_weight <= 1.0:  # weight range
            raise ValueError("CHATBOT_KEYWORD_WEIGHT must be between 0 and 1")
        if self.max_context_chars < 500:  # too small for a passage
            raise ValueError("CHATBOT_MAX_CONTEXT_CHARS must be >= 500")
        if self.store_books < 1:  # the homepage needs at least one card
            raise ValueError("CHATBOT_STORE_BOOKS must be an integer >= 1")
        if not 0.0 <= self.store_min_similarity <= 1.0:  # cosine range
            raise ValueError("CHATBOT_STORE_MIN_SIMILARITY must be between 0 and 1")

    @property
    def dimension(self) -> int:  # vector size, for logs
        return resolve_model(self.embedding_model).dimension

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "RetrievalConfig":  # factory
        source = os.environ if env is None else env  # explicit mapping in tests
        return cls(  # validation happens in __post_init__
            embedding_model=_text(source, "CHATBOT_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
            vector_column=_optional_text(source, "CHATBOT_VECTOR_COLUMN"),
            top_k=_int(source, "CHATBOT_TOP_K", cls.top_k),
            min_score=_float(source, "CHATBOT_MIN_SCORE", cls.min_score),
            keyword_weight=_float(source, "CHATBOT_KEYWORD_WEIGHT", cls.keyword_weight),
            candidate_k=_int(source, "CHATBOT_CANDIDATE_K", cls.candidate_k),
            max_context_chars=_int(source, "CHATBOT_MAX_CONTEXT_CHARS", cls.max_context_chars),
            store_books=_int(source, "CHATBOT_STORE_BOOKS", cls.store_books),
            store_min_similarity=_float(
                source, "CHATBOT_STORE_MIN_SIMILARITY", cls.store_min_similarity
            ),
        )


def _text(source, name, default):  # non-empty string
    return (source.get(name) or "").strip() or default  # fall back on blank


def _optional_text(source, name):  # optional string
    value = (source.get(name) or "").strip()  # trim
    return value or None  # blank => None


def _int(source, name, default):  # int parser
    raw = (source.get(name) or "").strip()  # env value
    if not raw:  # missing
        return default  # default
    try:
        return int(raw)  # parse
    except ValueError as exc:  # bad value
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc


def _float(source, name, default):  # float parser
    raw = (source.get(name) or "").strip()  # env value
    if not raw:  # missing
        return default  # default
    try:
        return float(raw)  # parse
    except ValueError as exc:  # bad value
        raise ValueError(f"{name} must be a number, got {raw!r}") from exc