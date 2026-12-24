"""Backend-facing service for the homepage LangGraph agent."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterator, Optional

from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel

from ai_features.homepage_agent.homepage_agent import HomepageAgent
from ai_features.homepage_agent.personalized_tools import HomepagePersonalization


class HomepageChatResponse(BaseModel):
    """Stable response shape for a backend endpoint."""

    answer: str
    thread_id: str


class HomepageAgentService:
    """Construct and invoke the homepage agent for one backend request."""

    def __init__(
        self,
        *,
        recommendation_service: Optional[Any] = None,
        preview_service: Optional[Any] = None,
        why_recommended_service: Optional[Any] = None,
        llm: Optional[Any] = None,
        checkpointer: Optional[Any] = None,
    ) -> None:
        self.recommendation_service = recommendation_service
        self.preview_service = preview_service
        self.why_recommended_service = why_recommended_service
        self.llm = llm
        self.checkpointer = checkpointer or MemorySaver()

    def respond(
        self,
        *,
        question: str,
        session_id: str,
        user_id: Optional[str] = None,
        language: Optional[str] = None,
    ) -> HomepageChatResponse:
        """Run one homepage turn using the supplied session and user context."""
        answer_language = language or _detect_language(question)
        thread_id = self._thread_id(
            session_id=session_id,
            user_id=user_id,
        )
        personalization = self._personalization(user_id)
        agent = HomepageAgent(
            personalization=personalization,
            llm=self.llm,
            checkpointer=self.checkpointer,
        )
        state = agent.invoke(
            self._with_language_hint(question, answer_language),
            thread_id=thread_id,
        )
        return HomepageChatResponse(
            answer=agent.final_text(state),
            thread_id=thread_id,
        )

    def stream_trace(
        self,
        *,
        question: str,
        session_id: str,
        user_id: Optional[str] = None,
        language: Optional[str] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Stream sanitized LangGraph node/tool events for debugging."""
        answer_language = language or _detect_language(question)
        thread_id = self._thread_id(
            session_id=session_id,
            user_id=user_id,
        )
        personalization = self._personalization(user_id)
        agent = HomepageAgent(
            personalization=personalization,
            llm=self.llm,
            checkpointer=self.checkpointer,
        )
        input_state = {
            "messages": [
                _human_message(
                    self._with_language_hint(question, answer_language)
                )
            ],
            "steps": 0,
            "language": answer_language,
        }
        last_answer = ""
        for update in agent.graph.stream(
            input_state,
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates",
        ):
            trace = _serialize_trace_update(update)
            if trace.get("answer"):
                last_answer = trace["answer"]
            yield {
                "thread_id": thread_id,
                **trace,
            }
        yield {
            "thread_id": thread_id,
            "node": "complete",
            "answer": last_answer,
        }

    def _personalization(
        self,
        user_id: Optional[str],
    ) -> Optional[HomepagePersonalization]:
        if not user_id:
            return None
        if self.recommendation_service is None or self.preview_service is None:
            return None
        return HomepagePersonalization(
            user_id=user_id,
            recommendation_service=self.recommendation_service,
            preview_service=self.preview_service,
            why_recommended_service=self.why_recommended_service,
        )

    @staticmethod
    def _thread_id(
        *,
        session_id: str,
        user_id: Optional[str],
    ) -> str:
        owner = f"user:{user_id}" if user_id else "anonymous"
        return f"{owner}:homepage:{session_id}"

    @staticmethod
    def _with_language_hint(question: str, language: str) -> str:
        return (
            f"{question}\n\n"
            f"[User language: {language.strip()}]\n"
            "[Answer in the user's language. Keep every book title exactly "
            "as returned by the tools; never translate or transliterate titles.]"
        )


def _detect_language(text: str) -> str:
    """Detect Arabic from Unicode characters; default to English."""
    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", text or ""))
    letters = len(re.findall(r"[^\W\d_]", text or "", flags=re.UNICODE))
    if arabic_chars >= 2 and arabic_chars >= max(1, letters // 4):
        return "ar"
    return "en"


def _human_message(content: str) -> Any:
    from langchain_core.messages import HumanMessage

    return HumanMessage(content=content)


def _serialize_trace_update(update: Dict[str, Any]) -> Dict[str, Any]:
    """Convert LangGraph update objects into terminal/frontend-safe values."""
    nodes = list(update.items())
    if not nodes:
        return {"node": "unknown", "events": []}

    node_name, payload = nodes[0]
    events = []
    answer = ""
    for message in payload.get("messages", []) if isinstance(payload, dict) else []:
        tool_calls = getattr(message, "tool_calls", None) or []
        for call in tool_calls:
            events.append(
                {
                    "type": "tool_call",
                    "name": call.get("name", ""),
                    "arguments": call.get("args", {}),
                }
            )
        content = str(getattr(message, "content", "") or "")
        if content:
            if message.__class__.__name__ == "ToolMessage":
                events.append(
                    {
                        "type": "tool_result",
                        "content": content[:4000],
                    }
                )
            else:
                answer = content
                events.append(
                    {
                        "type": "assistant_message",
                        "content": content,
                    }
                )
    return {
        "node": node_name,
        "events": events,
        "answer": answer,
    }
