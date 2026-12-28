"""LangGraph agent for the homepage chatbot.

The homepage agent is intentionally separate from the book-page RAG chatbot.
It can call catalog, similarity, personalization, and policy tools, then
return to the LLM for another step or finish with a user-facing answer.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool, tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import InjectedState, ToolNode
from typing_extensions import Annotated

from ai_features.book_assistant_chatbot.retrieval.database import (
    CatalogFieldUnavailable,
    RetrievalError,
)
from ai_features.homepage_agent.homepage_retriever import HomepageRetriever
from ai_features.homepage_agent.policies import PolicyRetriever
from ai_features.book_assistant_chatbot.schemas import BookQuery
from ai_features.homepage_agent.personalized_tools import HomepagePersonalization


class HomepageAgentState(TypedDict, total=False):
    messages: Annotated[List[BaseMessage], add_messages]
    steps: int
    shown_books: List[Dict[str, Any]]
    language: str


class HomepageAgent:
    """Build and invoke the homepage LangGraph agent."""

    def __init__(
        self,
        *,
        retriever: Optional[HomepageRetriever] = None,
        policy_retriever: Optional[PolicyRetriever] = None,
        personalization: Optional[HomepagePersonalization] = None,
        personalized_callback: Optional[Callable[[], Any]] = None,
        llm: Optional[Any] = None,
        checkpointer: Optional[Any] = None,
        max_steps: int = 8,
    ) -> None:
        self.retriever = retriever or HomepageRetriever()
        self.policy_retriever = policy_retriever or PolicyRetriever()
        self.personalization = personalization
        self.personalized_callback = personalized_callback
        self.max_steps = max(1, int(max_steps))

        self.tools = self._build_tools()
        self.llm = llm or _build_llm()
        self.tool_llm = self.llm.bind_tools(self.tools)
        self.graph = self._build_graph(
            checkpointer=checkpointer or MemorySaver()
        )

    def invoke(
        self,
        question: str,
        *,
        thread_id: str = "homepage-default",
        history: Optional[List[BaseMessage]] = None,
    ) -> Dict[str, Any]:
        """Run the graph and return the final state."""
        messages: List[BaseMessage] = list(history or [])
        messages.append(HumanMessage(content=question))
        return self.graph.invoke(
            {
                "messages": messages,
                "steps": 0,
                "language": _extract_user_language(question),
            },
            config={"configurable": {"thread_id": thread_id}},
        )

    def final_text(self, state: Dict[str, Any]) -> str:
        """Extract the final assistant text from a completed graph state."""
        for message in reversed(state.get("messages", [])):
            content = getattr(message, "content", "")
            if content:
                return str(content)
        return ""

    def _build_tools(self) -> List[StructuredTool]:
        @tool
        def catalog_search(
            semantic_query: str = "",
            min_rating: Optional[float] = None,
            min_price: Optional[float] = None,
            max_price: Optional[float] = None,
            min_pages: Optional[int] = None,
            max_pages: Optional[int] = None,
            available_only: bool = False,
            limit: int = 5,
        ) -> str:
            """Find bookstore books using topics and structured catalog filters."""
            plan = BookQuery(
                semantic_query=semantic_query.strip(),
                min_rating=min_rating,
                min_price=min_price,
                max_price=max_price,
                min_pages=min_pages,
                max_pages=max_pages,
                available_only=available_only,
                limit=max(1, min(int(limit), 20)),
            )
            try:
                cards = self.retriever.catalog_search(plan)
            except CatalogFieldUnavailable as exc:
                return json.dumps(
                    {"books": [], "error": exc.user_message},
                    ensure_ascii=False,
                )
            except RetrievalError as exc:
                return json.dumps(
                    {"books": [], "error": str(exc)},
                    ensure_ascii=False,
                )
            return json.dumps(
                {"books": [card.model_dump() for card in cards]},
                ensure_ascii=False,
            )

        @tool
        def book_lookup(title: str, limit: int = 5) -> str:
            """Find a specific catalog book by its exact or partial title."""
            cards = self.retriever.book_lookup(
                title,
                limit=max(1, min(int(limit), 20)),
            )
            return json.dumps(
                {"books": [card.model_dump() for card in cards]},
                ensure_ascii=False,
            )

        @tool
        def similar_books(book_id: str, limit: int = 5) -> str:
            """Find books semantically similar to a specific catalog book."""
            cards = self.retriever.similar_books(
                str(book_id),
                limit=max(1, min(int(limit), 20)),
            )
            return json.dumps(
                {"books": [card.model_dump() for card in cards]},
                ensure_ascii=False,
            )

        @tool
        def resolve_book_reference(
            reference: str,
            state: Annotated[HomepageAgentState, InjectedState],
        ) -> str:
            """Resolve a book title or a reference such as 'the second one'."""
            shown_books = list(state.get("shown_books") or [])
            normalized = " ".join(reference.casefold().split())

            ordinal = _ordinal_position(normalized)
            if ordinal is not None and ordinal <= len(shown_books):
                return json.dumps(
                    {"book": shown_books[ordinal - 1]},
                    ensure_ascii=False,
                )

            for book in shown_books:
                title = " ".join(
                    str(book.get("title") or "").casefold().split()
                )
                if normalized and (
                    normalized == title
                    or normalized in title
                    or title in normalized
                ):
                    return json.dumps({"book": book}, ensure_ascii=False)

            candidates = self.retriever.catalog_search(
                BookQuery(semantic_query=reference.strip(), limit=5)
            )
            return json.dumps(
                {
                    "candidates": [card.model_dump() for card in candidates],
                    "message": (
                        "Choose one candidate by book_id before calling "
                        "similar_books."
                    ),
                },
                ensure_ascii=False,
            )

        @tool
        def personalized_recommendation(limit: int = 5) -> str:
            """Recommend books using the current user's preferences and history."""
            if self.personalization is not None:
                result = self.personalization.recommend(limit=limit)
            elif self.personalized_callback is not None:
                result = self.personalized_callback()
            else:
                return json.dumps(
                    {
                        "books": [],
                        "error": (
                            "Personalized recommendations require authenticated "
                            "user context."
                        ),
                    },
                    ensure_ascii=False,
                )
            if isinstance(result, str):
                return result
            if hasattr(result, "model_dump"):
                result = result.model_dump()
            return json.dumps(result, ensure_ascii=False, default=str)

        @tool
        def user_profile_preferences() -> str:
            """Get the current authenticated user's reading preferences and goals."""
            if self.personalization is None:
                return json.dumps(
                    {
                        "error": (
                            "User profile preferences require authenticated "
                            "user context."
                        ),
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                self.personalization.profile_preferences(),
                ensure_ascii=False,
            )

        @tool
        def personalized_preview(
            book_id: str,
            state: Annotated[HomepageAgentState, InjectedState],
        ) -> str:
            """Generate a personalized preview for one selected book."""
            if self.personalization is None:
                return json.dumps(
                    {
                        "preview": "",
                        "error": (
                            "Personalized previews require authenticated "
                            "user context."
                        ),
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                self.personalization.preview(
                    book_id=str(book_id),
                    language=state.get("language", "en"),
                ),
                ensure_ascii=False,
            )

        @tool
        def why_recommended(book_id: str, state: Annotated[HomepageAgentState, InjectedState]) -> str:
            """Explain why a specific book was recommended to the current user. used only for the recommended books from the personalized_recommendation tool"""
            if self.personalization is None:
                return json.dumps(
                    {
                        "book_id": str(book_id),
                        "error": (
                            "Why Recommended requires authenticated "
                            "user context."
                        ),
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                self.personalization.why_recommended(book_id=str(book_id), language=state.get("language", "en")),
                ensure_ascii=False,
            )

        @tool
        def policy_search(question: str) -> str:
            """Search Ketaby store policies such as shipping, returns, and payments."""
            context = self.policy_retriever.retrieve(question)
            return json.dumps(
                {
                    "chunks": [
                        scored.chunk.text
                        for scored in context.chunks
                    ]
                },
                ensure_ascii=False,
            )

        return [
            catalog_search,
            book_lookup,
            resolve_book_reference,
            similar_books,
            personalized_recommendation,
            user_profile_preferences,
            personalized_preview,
            why_recommended,
            policy_search,
        ]

    def _build_graph(self, *, checkpointer: Any):
        graph = StateGraph(HomepageAgentState)
        graph.add_node("llm", self._llm_node)
        graph.add_node("tools", ToolNode(self.tools))
        graph.add_node("capture", self._capture_tool_results)
        graph.add_node("finish", self._finish_node)

        graph.add_edge(START, "llm")
        graph.add_conditional_edges(
            "llm",
            self._route_after_llm,
            {"tools": "tools", "finish": "finish"},
        )
        graph.add_edge("tools", "capture")
        graph.add_edge("capture", "llm")
        graph.add_edge("finish", END)
        return graph.compile(checkpointer=checkpointer)

    def _llm_node(self, state: HomepageAgentState) -> Dict[str, Any]:
        steps = int(state.get("steps", 0))
        if steps >= self.max_steps:
            return {"steps": steps}
        response = self.tool_llm.invoke(
            [
                SystemMessage(
                    content=(
                        _AGENT_SYSTEM
                        + "\n\nUser response language: "
                        + str(state.get("language", "en"))
                        + "\n\nPreviously shown books:\n"
                        + json.dumps(
                            state.get("shown_books") or [],
                            ensure_ascii=False,
                        )
                    )
                ),
                *state.get("messages", []),
            ]
        )
        return {"messages": [response], "steps": steps + 1}

    def _capture_tool_results(
        self,
        state: HomepageAgentState,
    ) -> Dict[str, Any]:
        """Persist the latest catalog cards for follow-up references."""
        shown_books = list(state.get("shown_books") or [])
        for message in reversed(state.get("messages", [])):
            if not isinstance(message, ToolMessage):
                continue
            try:
                payload = json.loads(str(message.content))
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            books = payload.get("books")
            if isinstance(books, list):
                shown_books = [
                    book for book in books if isinstance(book, dict)
                ]
                break
        return {"shown_books": shown_books}

    def _route_after_llm(self, state: HomepageAgentState) -> str:
        if int(state.get("steps", 0)) >= self.max_steps:
            return "finish"
        messages = state.get("messages", [])
        latest = messages[-1] if messages else None
        return "tools" if getattr(latest, "tool_calls", None) else "finish"

    def _finish_node(self, state: HomepageAgentState) -> Dict[str, Any]:
        response = self.llm.invoke(
            [
                SystemMessage(
                    content=(
                        _FINISH_SYSTEM
                        + "\n\nRespond in language: "
                        + str(state.get("language", "en"))
                    )
                ),
                *state.get("messages", []),
            ]
        )
        return {"messages": [response]}


_AGENT_SYSTEM = """You are Ketaby's homepage bookstore agent.
Use the available tools whenever the user asks for catalog data, personalized
recommendations, similar books, or store policies. You may call more than one
tool when the question requires multiple steps. Never write SQL or invent
catalog facts.
Always answer in the user's language, but copy book titles exactly as returned
by tools. Never translate or transliterate book titles.

For similar-book requests:
- If the user gives a title or says "the second one", call
  resolve_book_reference first.
- Then call similar_books with the resolved book_id.

For "why was this recommended?" requests:
- Resolve the referenced title or ordinal first when needed.
- Then call why_recommended with the resolved book_id.
- Use personalized_recommendation before why_recommended if the book was not
  already returned by the current recommendation results.

For questions about the user's own reading preferences, favorite authors, or
reading goals, call user_profile_preferences. Do not guess or invent profile
information.

If the question is unrelated to the bookstore, do not call a tool and explain
that you can help with books and store services."""

_FINISH_SYSTEM = """Answer the user's homepage question using only the tool
results and conversation context. Be concise, honest about empty results, and
keep exact book titles, ratings, prices, and page counts from the results.
If a tool reported an error or no results, explain that clearly.
Never translate or transliterate a book title."""


def _build_llm() -> Any:
    return ChatOpenAI(
        model=os.getenv("LLM_MODEL"),
        api_key=os.getenv("LLM_API_KEY"),
        base_url=os.getenv("LLM_BASE_URL"),
        temperature=0,
    )


def _ordinal_position(reference: str) -> Optional[int]:
    match = re.search(
        r"\b(?:the\s+)?(first|second|third|fourth|fifth|\d+)(?:\s+one)?\b",
        reference,
    )
    if not match:
        return None
    values = {
        "first": 1,
        "second": 2,
        "third": 3,
        "fourth": 4,
        "fifth": 5,
    }
    value = match.group(1)
    return values.get(value, int(value) if value.isdigit() else None)


def _extract_user_language(question: str) -> str:
    match = re.search(r"\[User language:\s*([^\]]+)\]", question or "", re.IGNORECASE)
    if match:
        return match.group(1).strip().casefold()
    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", question or ""))
    return "ar" if arabic_chars >= 2 else "en"
