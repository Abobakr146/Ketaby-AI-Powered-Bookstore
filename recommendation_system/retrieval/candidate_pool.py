# new
"""Turn retrieval hits into the per-candidate signals scoring consumes.

One job: `build_candidate_signals` runs the retrieval queries (one per
seed book, one per user goal) and keeps the per-query score maps — the
Behavioral signal needs "how similar is THIS interacted book to the
candidate", not just one merged number.

Which books get scored is NOT decided here. The engine scores every
eligible book: retrieval supplies a semantic score where it has one, and
MMR's metadata diversity plus the exploration tier both need the full
eligible set, so a top-k hit list must never act as a filter.

Missing retrieval score means 0.0 (not None): a pair that was never
retrieved is "no detected similarity", which is a real value, unlike a
missing embedding.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Mapping, Sequence

from retrieval.retriever import CandidateRetriever
from ai_features.schemas.user import User


@dataclass(frozen=True)
class CandidateSignals:
    """Retrieval scores, kept per query so evidence stays specific."""

    # seed_book_id -> {candidate_book_id: similarity}
    book_scores: Mapping[str, Mapping[str, float]] = field(default_factory=dict)
    # goal index -> {candidate_book_id: similarity}
    goal_scores: Mapping[int, Mapping[str, float]] = field(default_factory=dict)

    def semantic_for_book_pair(
        self, seed_book_id: str, candidate_book_id: str
    ) -> float:
        """Similarity between an interacted book and a candidate."""
        return float(
            self.book_scores.get(seed_book_id, {}).get(candidate_book_id, 0.0)
        )

    def semantic_for_goal(self, goal_index: int, candidate_book_id: str) -> float:
        """Similarity between one of the user's goals and a candidate."""
        return float(self.goal_scores.get(goal_index, {}).get(candidate_book_id, 0.0))


def build_candidate_signals(
    *,
    user: User,
    interacted_book_ids: Sequence[str],
    candidate_book_ids: Sequence[str],
    retriever: CandidateRetriever,
    config,
) -> CandidateSignals:
    """Run every retrieval query this user needs, once.

    The eligibility filter is passed INTO the retriever, so the top-k
    is chosen among eligible books only: an ineligible book can never
    occupy a slot. The post-filter below is a defensive check for
    retriever implementations that ignore `book_ids`.
    """
    candidate_ids = list(dict.fromkeys(candidate_book_ids))
    candidate_id_set = set(candidate_ids)
    per_query_k = config.retrieval.per_query_k

    book_scores: Dict[str, Dict[str, float]] = {}
    for seed_id in dict.fromkeys(interacted_book_ids):
        hits = retriever.search_by_book(
            seed_id, k=per_query_k, book_ids=candidate_ids
        )
        book_scores[seed_id] = {
            hit.book_id: hit.score
            for hit in hits
            if hit.book_id in candidate_id_set
        }

    goal_scores: Dict[int, Dict[str, float]] = {}
    for index, embedding in enumerate(user.goals_embeddings or []):
        if not embedding:
            continue
        hits = retriever.search_by_embedding(
            embedding, k=per_query_k, book_ids=candidate_ids
        )
        goal_scores[index] = {
            hit.book_id: hit.score
            for hit in hits
            if hit.book_id in candidate_id_set
        }

    return CandidateSignals(book_scores=book_scores, goal_scores=goal_scores)