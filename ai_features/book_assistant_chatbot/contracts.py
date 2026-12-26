"""Protocols the two halves agree on; no concrete imports."""  # keeps halves decoupled

from typing import Iterator, List, Protocol, Sequence  # typing

from ai_features.book_assistant_chatbot.schemas import (  # shared models
    BookCard,
    BookInfo,
    BookQuery,
    ChatMemory,
    ChatTurn,
    RetrievalContext,
    ScoredChunk,
)


class GeneratedAnswer(Protocol):  # minimal shape returned by generate()
    text: str  # only field the service reads


class ResponseGenerator(Protocol):  # implemented in generation/response_generator.py
    def generate(self, messages: Sequence[dict]) -> GeneratedAnswer: ...  # full answer
    def summarize(self, existing_summary: str, turns: Sequence[ChatTurn]) -> str: ...  # compaction


class StreamingGenerator(Protocol):  # implemented in generation/ with LangChain inside
    def stream(self, messages: Sequence[dict]) -> Iterator[str]: ...  # yields token deltas


class QueryPlanner(Protocol):  # homepage: question -> structured catalog query
    def plan(
        self,
        *,
        question: str,  # latest user message
        history: Sequence[ChatTurn] = (),  # recent turns for follow-ups
        shown_books: Sequence[BookCard] = (),  # cards already on screen
        capabilities: str = "",  # what the catalog can filter on today
    ) -> BookQuery: ...  # never raises: degrades to a plain semantic query


class QueryRewriter(Protocol):  # book page: resolve "it"/"التاني" into a search query
    def rewrite(self, question: str, history: Sequence[ChatTurn] = ()) -> str: ...  # standalone query


class ConversationMemory(Protocol):  # implemented in generation/conversation_manager.py
    """Conversation store. BOTH keys are OPAQUE strings produced by the service:
      user_id  -> "user:<id>" for logged-in users, "session:<uuid>" for anonymous visitors
      book_id  -> "book:<book_id>" for a book page, "home" for store + policies combined
    Implementations must not cast either key to int.
    """
    def load(self, user_id: str, book_id: str) -> ChatMemory: ...  # read conversation
    def recent_turns(self, memory: ChatMemory) -> List[ChatTurn]: ...  # prompt window
    def remember(self, user_id: str, book_id: str, question: str, answer: str) -> ChatMemory: ...
    def save(self, user_id: str, book_id: str, memory: ChatMemory) -> None: ...  # incl. shown_books
    def clear(self, user_id: str, book_id: str) -> None: ...  # delete one conversation


class ContextPromptBuilder(Protocol):  # one builder for all three scopes
    def __call__(
        self,
        *,
        context: RetrievalContext,  # scope + book/books/chunks/notes
        question: str,  # reader's question
        history: Sequence[ChatTurn] = (),  # recent turns
        summary: str = "",  # compressed older turns
        max_context_chars: int = 6000,  # passage budget
    ) -> List[dict]: ...  # ready-to-send chat messages: [{"role": ..., "content": ...}]