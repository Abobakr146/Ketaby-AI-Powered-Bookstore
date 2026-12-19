"""Hybrid rerank of the candidates returned by pgvector.

The database already computed cosine similarity with `<=>`. This module
only combines that score with keyword overlap, filters weak matches and
sorts the result. No numpy, no second cosine implementation.
"""

import re  # tokenizer
from typing import List, Sequence, Tuple  # typing

from ai_features.book_assistant_chatbot.schemas import BookChunk, ScoredChunk  # shared models

_WORD_RE = re.compile(r"[a-z0-9]+")  # lowercase word tokens
_STOPWORDS = {  # words with no retrieval signal
    "the", "and", "for", "are", "but", "not", "you", "your", "with", "this",
    "that", "from", "what", "which", "who", "how", "why", "when", "where",
    "does", "did", "can", "could", "would", "should", "about", "into", "its",
    "his", "her", "their", "them", "they", "there", "then", "than", "also",
    "book", "tell", "explain", "please", "give", "want", "know", "any",
}


def tokenize(text: str) -> set[str]:  # content words
    return {  # set => duplicates ignored
        word  # token
        for word in _WORD_RE.findall((text or "").lower())  # lowercase + split
        if len(word) > 2 and word not in _STOPWORDS  # drop short/stop words
    }


def keyword_score(query: str, text: str) -> float:  # 0..1 overlap
    query_terms = tokenize(query)  # question terms
    if not query_terms:  # nothing to match
        return 0.0  # neutral
    text_terms = tokenize(text)  # passage terms
    if not text_terms:  # empty passage
        return 0.0  # neutral
    return len(query_terms & text_terms) / len(query_terms)  # fraction matched


def hybrid_score(cosine: float, keyword: float, keyword_weight: float) -> float:  # blend
    weight = min(max(keyword_weight, 0.0), 1.0)  # clamp bad config
    return (1.0 - weight) * cosine + weight * keyword  # 0..1 for non-negative cosine


def rank_candidates(  # filter + sort + truncate
    query: str,  # question
    candidates: Sequence[Tuple[BookChunk, float]],  # (chunk, cosine) from the DB
    *,
    limit: int = 5,  # max results
    min_score: float = 0.25,  # drop weak matches
    keyword_weight: float = 0.3,  # hybrid weight
) -> List[ScoredChunk]:  # ranked passages
    scored: List[ScoredChunk] = []  # accumulator
    for chunk, cosine in candidates:  # each DB candidate
        if not chunk.text.strip():  # ignore empty text
            continue
        score = hybrid_score(cosine, keyword_score(query, chunk.text), keyword_weight)  # blend
        if score >= min_score:  # keep relevant passages only
            scored.append(ScoredChunk(chunk=chunk, score=round(score, 4)))  # round for display
    scored.sort(key=lambda item: (-item.score, item.chunk.chunk_index))  # desc score, stable ties
    return scored[:limit]  # top-k