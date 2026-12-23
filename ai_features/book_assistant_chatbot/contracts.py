"""Protocols the generation colleague must satisfy; no concrete imports."""  # keeps halves decoupled

from typing import List, Protocol, Sequence  # Protocol = structural typing

from ai_features.book_assistant_chatbot.schemas import BookInfo, ChatMemory, ChatTurn, ScoredChunk  # shared models


class GeneratedAnswer(Protocol):  # minimal shape returned by generate()
    text: str  # only field the service reads


class ResponseGenerator(Protocol):  # implemented in generation/response_generator.py
    def generate(self, messages: Sequence[dict]) -> GeneratedAnswer: ...  # chat completion
    def summarize(self, existing_summary: str, turns: Sequence[ChatTurn]) -> str: ...  # memory compaction


class ConversationMemory(Protocol):  # implemented in generation/conversation_manager.py
    def load(self, user_id: str, book_id: str) -> ChatMemory: ...  # read conversation
    def recent_turns(self, memory: ChatMemory) -> List[ChatTurn]: ...  # prompt window
    def remember(self, user_id: str, book_id: str, question: str, answer: str) -> ChatMemory: ...  # append + save
    def clear(self, user_id: str, book_id: str) -> None: ...  # delete one conversation


class PromptBuilder(Protocol):  # implemented in generation/prompt_template.py
    def __call__(  # called with keywords by the service
        self,
        *,
        book: BookInfo,  # metadata for <BOOK>
        chunks: Sequence[ScoredChunk],  # overview first, then ranked passages
        question: str,  # reader's question
        summary: str = "",  # compressed older turns
        max_context_chars: int = 6000,  # passage budget
    ) -> str: ...  # returns the user message