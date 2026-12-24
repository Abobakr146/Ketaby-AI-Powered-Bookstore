"""Store policies: ONE small text block, no chunks, no embeddings, no DB, no file IO.

The text lives in policies_text.POLICY_TEXT and is injected as the default.
Callers may override it with policy_text=... (e.g. Django passing a freshly
uploaded document) without touching this module.
"""

import logging  # warnings
from typing import Optional  # typing

from ai_features.homepage_agent.policies_text import POLICY_TEXT  # default document
from ai_features.book_assistant_chatbot.retrieval.retrieval_config import RetrievalConfig  # tuning
from ai_features.book_assistant_chatbot.schemas import BookChunk, RetrievalContext, ScoredChunk  # models

logger = logging.getLogger(__name__)  # module logger

POLICY_CHUNK_ID = "store-policies"  # stable id for citations
POLICY_DOCUMENT_ID = "store_policies"  # pseudo book_id required by BookChunk


class PolicyRetriever:
    def __init__(
        self,
        config: Optional[RetrievalConfig] = None,
        *,
        policy_text: Optional[str] = None,  # override the built-in document
    ) -> None:
        self.config = config or RetrievalConfig.from_env()  # kept for symmetry
        self._policy_text = POLICY_TEXT if policy_text is None else policy_text  # inline text wins

    def retrieve(self, question: str = "") -> RetrievalContext:
        """Return the whole policies text as one context chunk (question is unused)."""
        text = (self._policy_text or "").strip()  # whole document, no IO
        if not text:  # empty document configured
            logger.warning("Store policies text is empty.")
            return RetrievalContext(scope="policies")  # empty -> service replies gracefully

        chunk = BookChunk(  # reuse the shared model so prompt/citation code is unchanged
            chunk_id=POLICY_CHUNK_ID,
            book_id=POLICY_DOCUMENT_ID,
            chunk_index=0,  # only one chunk
            text=text,  # full policy text goes into the prompt
            chapter_path="Store Policies",  # citation label
            embedding=None,  # no embeddings needed
            is_metadata=False,  # real content, not a synthetic overview
        )
        return RetrievalContext(
            scope="policies",
            chunks=[ScoredChunk(chunk=chunk, score=1.0)],  # fixed score: always the whole doc
        )