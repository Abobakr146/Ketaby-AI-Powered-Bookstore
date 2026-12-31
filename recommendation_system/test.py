# new
"""Run the recommendation engine against the OLAP `features` schema.

    python recommendation_system/test.py --user 7e789f40
    python recommendation_system/test.py --user 00ce4aaa
    python recommendation_system/test.py --user 7e789f40 --no-llm

`--verify` checks two things, both against the live database:

    Level 1  PgVectorRetriever == numpy cosine, for every book pair.
    Level 2  retriever=None == retriever=PgVectorRetriever, end to end.

Exit code is 1 when either level fails, so it can gate CI.
"""

import argparse
import random
import sys
from pathlib import Path

# Engine modules import BOTH `config` / `scoring` / `ranking` (relative
# to recommendation_system/) and `ai_features` (repo root), so both
# roots must be importable when this file is run as a script.
REPO_ROOT = Path(__file__).resolve().parent.parent
RECOMMENDATION_ROOT = Path(__file__).resolve().parent
for _path in (str(REPO_ROOT), str(RECOMMENDATION_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from ai_features.db.loaders import (  # noqa: E402
    load_books_from_db,
    load_interactions_from_db,
    load_reader_data,
    load_states_from_db,
    load_users_from_db,
)
from recommendation_system.retrieval.pgvector_retriever import PgVectorRetriever  # noqa: E402
from recommendation_system.eligibility import filter_eligible_books  # noqa: E402
from ai_features.schemas.book import Book  # noqa: E402
from ai_features.schemas.interaction import Interaction  # noqa: E402
from ai_features.schemas.user_book_state import UserBookState  # noqa: E402
from recommendation_system.config.recommendation_config import RecommendationConfig  # noqa: E402
from recommendation_system.recommendation_engine import generate_recommendations  # noqa: E402
from recommendation_system.retrieval.candidate_pool import (  # noqa: E402
    build_candidate_signals,
)
from recommendation_system.scoring.final_score import calculate_score_breakdown  # noqa: E402
from recommendation_system.scoring.similarity_methods.semantic_similarity import (  # noqa: E402
    semantic_similarity,
)
from recommendation_system.scoring.user_state import determine_user_state  # noqa: E402

DEFAULT_LIMIT = 6
RANDOM_SEED = 42
# float4 (pgvector storage) vs float64 (numpy): measured worst-case
# difference is ~1e-7, so 1e-5 is loose enough to never flake.
TOLERANCE = 1e-5


# ---------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------

def resolve_user(users: dict, key: str) -> str:
    """Accept an exact UUID or a unique prefix (1,420 users exist)."""
    if key in users:
        return key
    matches = [uuid for uuid in users if uuid.startswith(key)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"Unknown user {key!r}")
    raise SystemExit(
        f"Ambiguous user {key!r}: {len(matches)} matches "
        f"(e.g. {', '.join(matches[:3])})"
    )


def load_runtime_inputs(user_uuid: str):
    """Everything generate_recommendations() needs for one reader."""
    books = load_books_from_db(include_embeddings=True)
    user, states, interactions = load_reader_data(
        user_uuid, include_embeddings=True
    )
    interacted_books = {
        interaction.book_id: books[interaction.book_id]
        for interaction in interactions
        if interaction.book_id in books
    }
    user_book_states = {state.book_id: state for state in states}
    return books, user, states, interactions, interacted_books, user_book_states


def run_engine(
    books: dict[str, Book],
    user,
    interactions: list[Interaction],
    interacted_books: dict[str, Book],
    user_book_states: dict[str, UserBookState],
    limit: int,
    retriever,
    config: RecommendationConfig | None = None,
):
    config = config or RecommendationConfig()
    return generate_recommendations(
        user=user,
        user_interactions=interactions,
        interacted_books=interacted_books,
        catalog_books=list(books.values()),
        user_book_states=user_book_states,
        config=config,
        limit=limit,
        rng=random.Random(RANDOM_SEED),
        retriever=retriever,
    )


# ---------------------------------------------------------------------
# Semantic diagnostics
# ---------------------------------------------------------------------

class RecordingRetriever:
    """Wraps a retriever and remembers the raw hits of every query."""

    def __init__(self, inner):
        self.inner = inner
        self.book_queries = []  # list of (seed_id, k, hits)
        self.goal_queries = []  # list of (k, hits)

    def search_by_book(self, book_id, k, book_ids=None):
        hits = self.inner.search_by_book(book_id, k, book_ids=book_ids)
        self.book_queries.append((book_id, k, hits))
        return hits

    def search_by_embedding(self, embedding, k, book_ids=None):
        hits = self.inner.search_by_embedding(embedding, k, book_ids=book_ids)
        self.goal_queries.append((k, hits))
        return hits


def collect_semantic_diagnostics(
    *,
    user,
    interactions,
    eligible_books,
    config: RecommendationConfig,
    retriever,
):
    """Build the same signals the engine uses, while recording raw hits."""
    recorder = RecordingRetriever(retriever)
    signals = build_candidate_signals(
        user=user,
        interacted_book_ids=[interaction.book_id for interaction in interactions],
        candidate_book_ids=[book.book_id for book in eligible_books],
        retriever=recorder,
        config=config,
    )
    return signals, recorder.book_queries, recorder.goal_queries


def _book_sort_key(book_id: str):
    return (0, int(book_id), "") if book_id.isdigit() else (1, 0, book_id)


def _short_title(books: dict[str, Book], book_id: str, width: int = 44) -> str:
    book = books.get(book_id)
    return (book.title[:width] if book and book.title else "")


def print_semantic_activity(
    user,
    interactions,
    books: dict[str, Book],
    eligible_books: list[Book],
    config: RecommendationConfig,
    signals,
    book_queries,
    goal_queries,
) -> None:
    eligible_ids = {book.book_id for book in eligible_books}

    seed_events: dict[str, list[str]] = {}
    for interaction in interactions:
        label = interaction.interaction_type.value
        if interaction.rating_value is not None:
            label += f"({interaction.rating_value})"
        seed_events.setdefault(interaction.book_id, []).append(label)

    print("\nSemantic similarity (pgvector top-k retrieval):")
    print("  backend:          pgvector cosine similarity, clamped to [0, 1]")
    print(f"  per_query_k:      {config.retrieval.per_query_k}")
    print(
        f"  eligible books:   {len(eligible_ids)}  "
        f"{', '.join(sorted(eligible_ids, key=_book_sort_key))}"
    )
    print("  rule:             eligible books are filtered BEFORE top-k/LIMIT")
    print("  rule:             ineligible books are never retrieved, so they cannot take a slot")
    print("  rule:             a book query excludes the seed book itself")
    print("  rule:             retrieved in top-k -> hit score; not retrieved -> 0.0")

    print(f"\n  Book queries: {len(book_queries)}  (one per distinct interacted book)")
    for seed_id, k, hits in book_queries:
        kept = sum(1 for hit in hits if hit.book_id in eligible_ids)
        events = ", ".join(seed_events.get(seed_id, []))
        print(
            f"\n    seed book {seed_id}  [{events}]  "
            f"{_short_title(books, seed_id)}"
        )
        print(f"      k={k}, returned {len(hits)} hit(s), kept {kept}")
        for position, hit in enumerate(hits, start=1):
            status = (
                "kept"
                if hit.book_id in eligible_ids
                else "dropped (not eligible)"
            )
            print(
                f"      {position:>2}. book {hit.book_id:<4} {hit.score:.4f}  "
                f"{status:<22} {_short_title(books, hit.book_id)}"
            )

    goals = user.goals or []
    goal_embeddings = user.goals_embeddings or []
    indexed_goals = [
        (index, embedding)
        for index, embedding in enumerate(goal_embeddings)
        if embedding
    ]

    print(f"\n  Goal queries: {len(goal_queries)}  (one per non-empty goal embedding)")
    for (index, _embedding), (k, hits) in zip(indexed_goals, goal_queries):
        goal_text = (
            goals[index] if index < len(goals) else "(no matching goal text)"
        )
        kept = sum(1 for hit in hits if hit.book_id in eligible_ids)
        print(f"\n    goal[{index}]: {goal_text}")
        print(f"      k={k}, returned {len(hits)} hit(s), kept {kept}")
        for position, hit in enumerate(hits, start=1):
            status = (
                "kept"
                if hit.book_id in eligible_ids
                else "dropped (not eligible)"
            )
            print(
                f"      {position:>2}. book {hit.book_id:<4} {hit.score:.4f}  "
                f"{status:<22} {_short_title(books, hit.book_id)}"
            )

    print("\n  Semantic scores handed to scoring (per eligible book):")
    for book in sorted(eligible_books, key=lambda item: _book_sort_key(item.book_id)):
        print(f"\n    book {book.book_id}  {_short_title(books, book.book_id)}")

        if indexed_goals:
            print("      goals, semantic_for_goal(goal_index, book_id):")
            goal_values = []
            for index, _embedding in indexed_goals:
                present = book.book_id in signals.goal_scores.get(index, {})
                value = signals.semantic_for_goal(index, book.book_id)
                goal_values.append(value)
                origin = "in top-k" if present else "not in top-k -> 0.0"
                print(f"        goal[{index}] = {value:.4f}  ({origin})")
            print(f"        goals max = {max(goal_values):.4f}")
        else:
            print("      goals: none (no usable goal embedding)")

        print("      behavioral, semantic_for_book_pair(seed_id, book_id):")
        for seed_id, _k, _hits in book_queries:
            present = book.book_id in signals.book_scores.get(seed_id, {})
            value = signals.semantic_for_book_pair(seed_id, book.book_id)
            origin = "in top-k" if present else "not in top-k -> 0.0"
            print(f"        seed {seed_id:<4} = {value:.4f}  ({origin})")


# ---------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------

def print_data_summary(books: dict[str, Book], users, interactions, states) -> None:
    print("Data loaded:")
    print(f"  books:        {len(books)}")
    print(f"  users:        {len(users)}")
    print(f"  interactions: {len(interactions)}")
    print(f"  states:       {len(states)}")

    dims = sorted(
        {
            len(book.embedding_representation)
            for book in books.values()
            if book.embedding_representation
        }
    )
    print(f"  book embedding dims: {dims or 'none'}")


def print_user_details(user, user_uuid: str, interactions, states, user_state: str) -> None:
    print(f"\nUser {user_uuid}:")
    print(f"  preferred_topics: {user.preferred_topics}")
    print(f"  favorite_authors: {user.favorite_authors}")
    print(f"  goals:            {user.goals}")
    print(f"  goal embeddings:  {len(user.goals_embeddings or [])}")
    print(f"  interactions:     {len(interactions)}")
    print(f"  states:           {len(states)}")
    print(f"  user_state:       {user_state}")


def print_result(result, books: dict[str, Book], verbose: bool) -> None:
    print(
        f"\nRecommendations (state={result.user_state}, "
        f"algorithm={result.algorithm_version}, items={len(result.items)}):"
    )
    print(f"  {'rank':>4}  {'book_id':<14} {'source':<13} {'score':>8}  title")
    print("  " + "-" * 72)

    for item in result.items:
        book = books.get(item.book_id)
        title = (book.title if book and book.title else "")[:40]
        score = "-" if item.score is None else f"{item.score:.4f}"
        print(
            f"  {item.rank:>4}  {item.book_id:<14} {item.source:<13} "
            f"{score:>8}  {title}"
        )
        if verbose and item.reasons:
            for reason in item.reasons:
                print(
                    f"          - {reason.reason_type.value:<28} "
                    f"contribution={reason.contribution:.4f}"
                )

    unique_ids = {item.book_id for item in result.items}
    personalized = sum(
        1 for item in result.items if item.source == "personalized"
    )
    with_reasons = sum(1 for item in result.items if item.reasons)

    print("\nChecks:")
    print(f"  unique books: {len(unique_ids)} / {len(result.items)}")
    print(f"  personalized: {personalized}")
    print(f"  with reasons: {with_reasons}")


def print_breakdowns(
    result,
    books: dict[str, Book],
    user,
    user_interactions,
    interacted_books: dict[str, Book],
    config: RecommendationConfig,
    signals,
) -> None:
    personalized = [
        item for item in result.items if item.source == "personalized"
    ]
    if not personalized:
        print("\nNo personalized items, so there is no breakdown to show.")
        return

    print("\nScore breakdown (top 3 personalized):")

    for item in personalized[:3]:
        book = books[item.book_id]
        breakdown = calculate_score_breakdown(
            book,
            user,
            user_interactions,
            interacted_books,
            config,
            result.user_state,
            signals,
        )

        score = "-" if item.score is None else f"{item.score:.4f}"
        print(f"\n  book {item.book_id} (score={score})")

        if breakdown is None:
            print("    breakdown: None")
            continue

        for signal, contribution in breakdown.contributions.items():
            print(f"    {signal:<12} contribution={contribution:.4f}")

        if breakdown.preference_breakdown is not None:
            parts = breakdown.preference_breakdown.contributions
            print(
                "    preference parts: "
                + ", ".join(f"{k}={v:.4f}" for k, v in parts.items())
            )

        for evidence in breakdown.behavioral_evidence[:3]:
            semantic = (
                "none"
                if evidence.semantic_similarity is None
                else f"{evidence.semantic_similarity:.3f}"
            )
            print(
                f"    behavioral from {evidence.interacted_book.book_id}: "
                f"metadata={evidence.metadata_similarity:.3f} "
                f"semantic={semantic} "
                f"contribution={evidence.contribution:.3f}"
            )


def print_explanations(result, user_uuid: str, books: dict[str, Book]) -> None:
    from ai_features.llm.client import LLMError, get_llm_client
    from recommendation_system.why_recommended.service import (
        WhyRecommendedService,
    )

    service = WhyRecommendedService(get_llm_client())
    for item in result.items:
        if not item.reasons:
            continue
        print(f"\n{books[item.book_id].title}")
        try:
            print(service.explain(user_uuid, item.book_id, item.reasons))
        except LLMError as exc:
            print(f"  (LLM unavailable: {exc})")


def print_user_cohorts() -> None:
    """Group users by goal — the 1,400 seeded users share 6 templates."""
    users = load_users_from_db()
    cohorts: dict[str, list[str]] = {}
    for user in users.values():
        key = user.goals[0] if user.goals else "(no goal)"
        cohorts.setdefault(key, []).append(user.user_uuid)

    for goal, uuids in sorted(cohorts.items(), key=lambda pair: -len(pair[1])):
        print(f"\n{len(uuids):>5}x  {goal[:78]}")
        # A short cohort is a hand-written persona: show every UUID.
        if len(uuids) <= 25:
            for uuid in sorted(uuids):
                print(f"         {uuid}")


# ---------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------

def verify_retriever(books: dict[str, Book]) -> float:
    """Level 1: every book pair, pgvector vs numpy cosine."""
    retriever = PgVectorRetriever()
    book_ids = sorted(books)
    if len(book_ids) < 2:
        print("  level 1: SKIP (fewer than 2 books)")
        return 0.0

    worst = 0.0
    for book_id in book_ids:
        hits = {
            hit.book_id: hit.score
            for hit in retriever.search_by_book(book_id, k=len(book_ids) - 1)
        }
        for other_id in book_ids:
            if other_id == book_id:
                continue
            exact = semantic_similarity(
                books[book_id].embedding_representation,
                books[other_id].embedding_representation,
            )
            if exact is None:
                continue
            if other_id not in hits:
                print(f"  level 1: MISSING {book_id} -> {other_id}")
                return float("inf")
            worst = max(worst, abs(exact - hits[other_id]))

    verdict = "PASS" if worst <= TOLERANCE else "FAIL"
    print(f"  level 1: max |numpy - pgvector| = {worst:.2e}  {verdict}")
    return worst


def _sample_users(users: dict[str, object], size: int) -> list[str]:
    """Deterministic spread over the whole user table."""
    ordered = sorted(users)
    if size >= len(ordered):
        return ordered
    step = max(1, len(ordered) // size)
    return ordered[::step][:size]


def verify_pipeline(sample_size: int, limit: int) -> float:
    """Level 2: retriever=None vs pgvector, full pipeline per user."""
    retriever = PgVectorRetriever()
    users = load_users_from_db()
    sample = _sample_users(users, sample_size)
    worst = 0.0
    failures = 0

    for user_uuid in sample:
        (
            books,
            user,
            _states,
            interactions,
            interacted_books,
            user_book_states,
        ) = load_runtime_inputs(user_uuid)

        baseline = run_engine(
            books, user, interactions, interacted_books,
            user_book_states, limit, retriever=None,
        )
        retrieved = run_engine(
            books, user, interactions, interacted_books,
            user_book_states, limit, retriever=retriever,
        )

        baseline_ids = [item.book_id for item in baseline.items]
        retrieved_ids = [item.book_id for item in retrieved.items]
        if baseline_ids != retrieved_ids:
            failures += 1
            print(f"  level 2: ORDER MISMATCH {user_uuid}: {baseline_ids} vs {retrieved_ids}")
            continue

        for left, right in zip(baseline.items, retrieved.items):
            if left.score is None or right.score is None:
                continue
            worst = max(worst, abs(left.score - right.score))

    verdict = "PASS" if failures == 0 and worst <= TOLERANCE else "FAIL"
    print(
        f"  level 2: {len(sample)} users, {failures} order mismatches, "
        f"max |dn| = {worst:.2e}  {verdict}"
    )
    return float("inf") if failures else worst


# ---------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", help="UUID or unique prefix")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--no-llm", action="store_true",
                        help="skip the Why Recommended paragraph")
    parser.add_argument("--no-breakdown", action="store_true",
                        help="skip the per-book score breakdown")
    parser.add_argument("--no-semantic", action="store_true",
                        help="skip the semantic retrieval trace")
    parser.add_argument("--verbose", action="store_true",
                        help="print per-reason contributions")
    parser.add_argument("--list-users", action="store_true",
                        help="group users by goal and exit")
    parser.add_argument("--verify", action="store_true",
                        help="compare pgvector against the numpy path")
    parser.add_argument("--verify-sample", type=int, default=20,
                        help="users for level 2 (default: 20)")
    args = parser.parse_args()

    if args.list_users:
        print_user_cohorts()
        return

    if args.verify:
        print("Verifying pgvector retrieval against the numpy baseline...")
        level1 = verify_retriever(load_books_from_db(include_embeddings=True))
        level2 = verify_pipeline(args.verify_sample, args.limit)
        if level1 > TOLERANCE or level2 > TOLERANCE:
            raise SystemExit(1)
        return

    if not args.user:
        parser.error("--user is required unless --verify or --list-users is used")

    books = load_books_from_db(include_embeddings=True)
    users = load_users_from_db()
    all_interactions = load_interactions_from_db()
    all_states = load_states_from_db()
    print_data_summary(books, users, all_interactions, all_states)

    user_uuid = resolve_user(users, args.user)
    (
        books,
        user,
        states,
        interactions,
        interacted_books,
        user_book_states,
    ) = load_runtime_inputs(user_uuid)

    config = RecommendationConfig()
    user_state = determine_user_state(interactions, config)
    print_user_details(user, user_uuid, interactions, states, user_state)

    retriever = PgVectorRetriever()
    result = run_engine(
        books, user, interactions, interacted_books,
        user_book_states, args.limit, retriever=retriever, config=config,
    )
    print_result(result, books, args.verbose)

    eligible_books = filter_eligible_books(
        list(books.values()), user_book_states
    )
    signals = None
    book_queries = []
    goal_queries = []
    if eligible_books and (not args.no_breakdown or not args.no_semantic):
        signals, book_queries, goal_queries = collect_semantic_diagnostics(
            user=user,
            interactions=interactions,
            eligible_books=eligible_books,
            config=config,
            retriever=retriever,
        )

    if not args.no_breakdown:
        print_breakdowns(
            result, books, user, interactions, interacted_books,
            config, signals,
        )

    if not args.no_semantic:
        if eligible_books:
            print_semantic_activity(
                user, interactions, books, eligible_books, config,
                signals, book_queries, goal_queries,
            )
        else:
            print("\nSemantic similarity: skipped (no eligible books).")

    if not args.no_llm:
        print_explanations(result, user_uuid, books)


if __name__ == "__main__":
    main()