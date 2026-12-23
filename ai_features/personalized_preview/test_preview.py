# Tests the personalized preview end-to-end against the OLAP `features` schema.
#
# Context only (no LLM call):
#     python ai_features/personalized_preview/test_preview.py --user 7e789f40 --no-llm
#
# Full run with the real LLM:
#     python ai_features/personalized_preview/test_preview.py --user 7e789f40
#
# Pick a specific target book:
#     python ai_features/personalized_preview/test_preview.py --user 7e789f40 --book 71
#
# Run from the repository root.

import argparse
import json
import sys
from pathlib import Path


def _find_repo_root(start: Path) -> Path:
    """Walk up until we find the folder containing ai_features/."""
    for candidate in (start, *start.parents):
        if (candidate / "ai_features").is_dir():
            return candidate
    raise SystemExit(f"Could not find the repository root above {start}")


REPO_ROOT = _find_repo_root(Path(__file__).resolve().parent)

# Running `python ai_features/personalized_preview/test_preview.py` puts the
# script's folder on sys.path, not the repo root. Add the root so the
# `ai_features` package imports work.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_features.personalized_preview.context_builder import build_reader_context
from ai_features.db.loaders import (
    DatabaseLoadError,
    load_books_from_db,
    load_interactions_from_db,
    load_states_from_db,
    load_users_from_db,
)
from ai_features.personalized_preview.prompts import SYSTEM_PROMPT, build_user_prompt
from ai_features.personalized_preview.schemas import PreviewRequest


# ---------------------------------------------------------------------------
# Selection helpers
# ---------------------------------------------------------------------------

def resolve_user(users, key: str) -> str:
    """Accept a full UUID or a unique prefix."""
    key = key.strip().lower()
    if key in users:
        return key

    matches = [user_uuid for user_uuid in users if user_uuid.startswith(key)]
    if len(matches) == 1:
        return matches[0]

    sample = "\n  ".join(sorted(users)[:20])
    raise SystemExit(
        f"Unknown or ambiguous user {key!r}.\n"
        f"First 20 available users:\n  {sample}"
    )


def pick_target_book(books, user_uuid, states, interactions, requested):
    """Return the requested book, or the first available book the user has not seen."""
    if requested:
        if requested not in books:
            raise SystemExit(
                f"Unknown book {requested!r}. Available: {sorted(books)}"
            )
        return books[requested]

    seen = {state.book_id for state in states if state.user_uuid == user_uuid}
    seen |= {item.book_id for item in interactions if item.user_uuid == user_uuid}

    for book_id in sorted(books):
        if book_id not in seen and books[book_id].is_available:
            return books[book_id]

    raise SystemExit("Every available book was already seen by this user.")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def print_context(user, context) -> None:
    print(f"\nUser {user.user_uuid}")
    print(f"  goals:            {user.goals}")
    print(f"  preferred_topics: {user.preferred_topics}")
    print(f"  favorite_authors: {user.favorite_authors}")
    print(f"  goals_embeddings: {len(user.goals_embeddings or [])} vector(s)")
    print(f"\nReader context: {len(context.books)} book(s)")

    for index, book in enumerate(context.books, start=1):
        print(f"  {index}. topics={book.book_topics}")
        print(f"     state_signals={book.state_signals}")
        print(
            "     interactions="
            f"{[(item.interaction_type, item.rating_value) for item in book.interactions]}"
        )
        print(f"     chapters_level2={len(book.book_chapters_level2)}")


def run_llm(prompt: str) -> None:
    from ai_features.llm.client import get_llm_client

    client = get_llm_client()
    response = client.generate(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
    )

    print("\n" + "=" * 72)
    print(response.text)
    print("=" * 72)
    print(f"\nmodel:    {response.model}")
    print(f"usage:    {response.usage}")
    print(f"latency:  {response.latency_s:.1f}s")
    print(f"attempts: {response.attempts}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="7e789f40", help="user uuid or prefix")
    parser.add_argument("--book", default=None, help="target book id")
    parser.add_argument(
        "--no-llm", action="store_true", help="skip the llm call (debugging only)"
    )
    parser.add_argument(
        "--max-chapters",
        type=int,
        default=0,
        help="keep only the first N chapter titles (0 = all)",
    )
    parser.add_argument("--dump", default=None, help="write the request JSON here")
    args = parser.parse_args()

    # 1. Load the catalog and the reader list from the `features` schema.
    try:
        books = load_books_from_db()
        users = load_users_from_db()
    except DatabaseLoadError as exc:
        raise SystemExit(f"Database error: {exc}")

    print(f"Loaded from features schema: {len(books)} books, {len(users)} users")

    # 2. Resolve the CLI's full UUID or unique prefix.
    user_uuid = resolve_user(users, args.user)
    user = users[user_uuid]

    # 3. Load this reader's current states and interactions.
    try:
        states = load_states_from_db(user_uuid)
        interactions = load_interactions_from_db(user_uuid)
    except DatabaseLoadError as exc:
        raise SystemExit(f"Database error: {exc}")

    print(
        f"Reader records: {len(states)} states, "
        f"{len(interactions)} interactions"
    )

    # 4. Build the same PreviewContext the service would build.
    context = build_reader_context(user, states, interactions, books)
    print_context(user, context)

    # 5. Pick a target book and build the PreviewRequest.
    target = pick_target_book(books, user_uuid, states, interactions, args.book)
    print(f"\nTarget book: {target.book_id} - {target.title}")
    print(f"  chapters_level2={len(target.chapters_level_2)}")

    if args.max_chapters > 0:
        for book in context.books:
            book.book_chapters_level2 = book.book_chapters_level2[: args.max_chapters]
            for item in book.interactions:
                item.book_chapters_level2 = (
                    item.book_chapters_level2[: args.max_chapters]
                )
        target_chapters = target.chapters_level_2[: args.max_chapters]
    else:
        target_chapters = target.chapters_level_2

    request = PreviewRequest(
        book_title=target.title or "",
        book_description=target.description,
        book_topics=list(target.topics),
        book_related_subjects=list(target.related_subjects),
        book_chapters_level2=list(target_chapters),
        reader_context=context,
    )

    prompt = build_user_prompt(request.model_dump())
    print(f"\nPrompt: {len(prompt)} chars (~{len(prompt) // 4} tokens)")

    if args.dump:
        Path(args.dump).write_text(
            json.dumps(request.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Request JSON written to {args.dump}")

    if not args.no_llm:
        run_llm(prompt)


if __name__ == "__main__":
    main()
    
    
# python ai_features\personalized_preview\test_preview.py --user 0b98c80e --book 76        