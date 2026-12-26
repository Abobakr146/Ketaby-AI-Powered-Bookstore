"""Interactive homepage-agent trace runner.

Run from the repository root:

    python -m ai_features.homepage_agent.test_interactive

This prints the LangGraph ReAct loop for every question:

    LLM decision -> tool call -> tool result -> next LLM decision -> final answer

The runner performs no database writes. Personalized tools require the backend
to inject recommendation and preview services; without them, the agent reports
that authenticated personalization is unavailable.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from ai_features.llm.client import get_llm_client
from ai_features.personalized_preview.service import PersonalizedPreviewService
from ai_features.homepage_agent.service import HomepageAgentService
from recommendation_system.why_recommended.service import WhyRecommendedService


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive homepage agent trace")
    parser.add_argument("--session-id", default="interactive-homepage")
    parser.add_argument("--user-id", default=None)
    parser.add_argument("--language", default=None)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    recommendation_root = repo_root / "recommendation_system"
    if str(recommendation_root) not in sys.path:
        sys.path.insert(0, str(recommendation_root))
    load_dotenv(repo_root / "ai_features" / ".env")
    load_dotenv(repo_root / ".env")

    recommendation_service = None
    preview_service = None
    why_recommended_service = None
    if args.user_id:
        (
            recommendation_service,
            preview_service,
            why_recommended_service,
        ) = _build_personalization_services()

    service = HomepageAgentService(
        recommendation_service=recommendation_service,
        preview_service=preview_service,
        why_recommended_service=why_recommended_service,
    )
    print("Homepage LangGraph interactive test")
    print("Press Enter on an empty question to quit.")

    while True:
        try:
            question = input("\nQuestion> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            break

        print("\n========== REACT TRACE ==========")
        final_answer = ""
        step = 0
        try:
            for event in service.stream_trace(
                question=question,
                session_id=args.session_id,
                user_id=args.user_id,
                language=args.language,
            ):
                node = event.get("node", "unknown")
                if node == "complete":
                    if event.get("answer"):
                        final_answer = event["answer"]
                    continue

                step += 1
                if node == "capture":
                    print(f"\n[Step {step}] MEMORY")
                    print("  └─ Saved books for follow-up references")
                    continue

                print(f"\n[Step {step}] {node.upper()}")
                for item in event.get("events", []):
                    event_type = item.get("type")
                    if event_type == "tool_call":
                        print("  ├─ THINK")
                        print("  │  The agent decided to use a tool.")
                        print("  ├─ ACT")
                        print(f"  │  {item.get('name')}(")
                        arguments = item.get("arguments") or {}
                        formatted_arguments = json.dumps(
                            arguments,
                            ensure_ascii=False,
                            indent=2,
                        ).replace("\n", "\n  │  ")
                        print(f"  │  {formatted_arguments}")
                        print("  │  )")
                    elif event_type == "tool_result":
                        print("  ├─ OBSERVE")
                        _print_tool_result(item.get("content", ""))
                    elif event_type == "assistant_message":
                        if node == "finish":
                            print("  └─ FINAL RESPONSE GENERATED")
                        else:
                            print("  └─ THINK")
                            print("     The agent has enough information to answer.")
                if event.get("answer"):
                    final_answer = event["answer"]
        except Exception as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}")
            continue

        print("\n========== FINAL ANSWER ==========")
        print(final_answer or "(no final answer)")


def _indent(value: str) -> str:
    return "\n".join(f"    {line}" for line in str(value).splitlines())


def _print_tool_result(content: str) -> None:
    """Print useful tool output without flooding the terminal with JSON."""
    try:
        payload = json.loads(str(content))
    except (TypeError, ValueError, json.JSONDecodeError):
        print(_indent(str(content)[:1200]))
        return

    if isinstance(payload.get("books"), list):
        books = payload["books"]
        print(f"  │  books returned: {len(books)}")
        for index, book in enumerate(books, start=1):
            title = book.get("title", "(untitled)")
            book_id = book.get("book_id", "?")
            similarity = book.get("similarity")
            rating = book.get("average_rating")
            details = [f"id={book_id}"]
            if similarity is not None:
                details.append(f"similarity={float(similarity):.4f}")
            if rating is not None:
                details.append(f"rating={rating}")
            print(f"  │  {index}. {title} ({', '.join(details)})")
        if payload.get("error"):
            print(f"  │  error: {payload['error']}")
        return

    if "book" in payload and isinstance(payload["book"], dict):
        book = payload["book"]
        print(
            f"  │  resolved: {book.get('title', '(untitled)')} "
            f"(id={book.get('book_id', '?')})"
        )
        return

    if "preview" in payload:
        print(f"  │  preview: {_short(payload.get('preview', ''), 300)}")
        return

    if "chunks" in payload:
        print(f"  │  policy chunks: {len(payload['chunks'])}")
        return

    if payload.get("error"):
        print(f"  │  error: {payload['error']}")
        return

    if "explanation" in payload:
        title = payload.get("book_title", "(untitled)")
        print(f"  │  explanation for: {title}")
        print(f"  │  {_short(payload.get('explanation', ''), 700)}")
        return

    print(_indent(json.dumps(payload, ensure_ascii=False)[:1200]))


def _short(value: str, limit: int) -> str:
    clean = " ".join(str(value or "").split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


class NoOpCache:
    """Disable application caching while preserving the cache interface."""

    def get(self, key: str) -> None:
        return None

    def set(self, key: str, value: Any, ttl: int) -> None:
        return None

    def delete(self, key: str) -> None:
        return None


def _build_personalization_services():
    """Build recommendation, preview, and explanation services for a user test."""
    from recommendation_system.config.recommendation_config import RecommendationConfig
    from recommendation_system.recommendation_service import RecommendationService
    from recommendation_system.retrieval.pgvector_retriever import (
        PgVectorRetriever,
    )

    cache = NoOpCache()
    recommendation_service = RecommendationService(
        cache=cache,
        config=RecommendationConfig(),
        retriever=PgVectorRetriever(),
    )
    client = get_llm_client()
    preview_service = PersonalizedPreviewService(
        client=client,
        cache=cache,
    )
    why_recommended_service = WhyRecommendedService(client=client)
    return recommendation_service, preview_service, why_recommended_service


if __name__ == "__main__":
    main()


# python -m ai_features.homepage_agent.test_homepage_agent --user-id 02f6310a-bc18-49d2-b29e-89da0fa1a6f4 --session-id test-1
