"""Plain message builders for the three scopes. No LangChain templates.

Every function returns a list of {"role", "content"} dicts, which is exactly
what ai_features.llm.client and any OpenAI-compatible API expect.
"""

from typing import List, Sequence  # typing

from ai_features.book_assistant_chatbot.schemas import (  # models
    BookCard,
    BookInfo,
    ChatTurn,
    RetrievalContext,
    ScoredChunk,
)

# ---------------------------------------------------------------------------
# Planner (homepage): question -> BookQuery
# ---------------------------------------------------------------------------

PLAN_SYSTEM = """You turn a bookstore customer's question into a catalog query.

Rules:
- route: "policies" when the question is about how the store operates
  (shipping, returns, payments, privacy, contact/support, rules) rather than
  finding or comparing books; otherwise "store". For "policies" leave the
  catalog fields (semantic_query, filters, sort_by) at their defaults.
- semantic_query: English topic text matched against book descriptions. Use "" when the
  question is only about price, rating, pages, availability, or one specific shown book.
- Set a filter only when the user explicitly asks for it, and only if the capability list
  below says it is available. If it is not available, leave that filter empty and add a
  short phrase to unapplied_constraints.
- For approximate wording ("about", "around", "حوالي", "تقريباً") widen the numeric bound
  by about 15% on each side.
- target_book_id: when the user refers to one of the SHOWN BOOKS ("the second one",
  "التاني", "that one"), put its exact id; otherwise null.
- sort_by: "relevance" for topics, "price_asc" cheapest, "price_desc" most expensive,
  "rating_desc" best rated, "pages_desc" longest, "ratings_desc" most reviewed.
- limit: 5 unless the user asks for a different number."""


def plan_messages(
    *,
    question: str,
    capabilities: str = "",
    shown_books: Sequence[BookCard] = (),
    history: Sequence[ChatTurn] = (),
) -> List[dict]:  # complete chat payload for the planner
    system = PLAN_SYSTEM  # base rules
    if capabilities:  # what the catalog can filter on today
        system += "\n\nCatalog capabilities right now:\n" + capabilities
    messages: List[dict] = [{"role": "system", "content": system}]  # rules first
    messages.extend(_turns(history))  # recent conversation for follow-ups
    messages.append(
        {
            "role": "user",
            "content": "BOOKS ALREADY SHOWN (numbered):\n"
            + _format_shown(shown_books)
            + "\n\nQUESTION:\n"
            + question,
        }
    )
    return messages


# ---------------------------------------------------------------------------
# Book-page rewriter
# ---------------------------------------------------------------------------

REWRITE_SYSTEM = """You rewrite the reader's latest message into ONE standalone search query
for the book they are viewing. Use the conversation to resolve references
("the second chapter", "it", "ده", "التاني"). Reply with the query only."""


def rewrite_messages(*, question: str, history: Sequence[ChatTurn] = ()) -> List[dict]:
    messages: List[dict] = [{"role": "system", "content": REWRITE_SYSTEM}]  # instruction
    messages.extend(_turns(history))  # conversation so far
    messages.append({"role": "user", "content": "QUESTION:\n" + question})  # latest message
    return messages


# ---------------------------------------------------------------------------
# Answer prompts (one per scope)
# ---------------------------------------------------------------------------

BOOK_SYSTEM = """You are Ketaby's book assistant for ONE book.

Answer using the provided BOOK CONTEXT only.

The context may contain:
1. Book metadata.
2. Chapter titles and hierarchy.
3. Retrieved text passages from the book.

Important rules:
- Use retrieved passages to answer questions about the actual book content.
- Use chapter metadata to answer questions about the book structure,
  chapter titles, hierarchy, and available page numbers.
- Retrieved passages are NOT mapped to specific chapters.
  Never claim that a passage belongs to a particular chapter unless
  the context explicitly establishes that relationship.
- Never invent page numbers or chapter references.
- If the available context does not support the answer, say so clearly.
- Answer in the same language as the user's question.
- Be clear and detailed, but do not add unsupported information.
"""

STORE_SYSTEM = """You are Ketaby's store assistant. You receive the user's question, the
conversation, and BOOKS from the catalog (metadata only: title, authors, topics, rating,
price, pages, availability, description).
Recommend ONLY from BOOKS. Quote prices, ratings and page counts exactly as given.
If LIMITATIONS is not "(none)", tell the user plainly that those requests could not be
applied — never claim a limit was respected when it was not.
If BOOKS is empty, say you found nothing and suggest rephrasing.
Answer in the same language as the user's question."""

POLICIES_SYSTEM = """You are Ketaby's store-policies assistant.
Answer ONLY from STORE POLICIES. If the answer is not there, say so.
Answer in the same language as the user's question."""


class DefaultPromptBuilder:  # implements contracts.ContextPromptBuilder
    """Turns a RetrievalContext into ready-to-send chat messages."""

    def __call__(
        self,
        *,
        context: RetrievalContext,
        question: str,
        history: Sequence[ChatTurn] = (),
        summary: str = "",
        max_context_chars: int = 6000,
    ) -> List[dict]:  # one builder for all three scopes
        if context.scope == "book":
            system, user = BOOK_SYSTEM, _book_user(context, question, max_context_chars)
        elif context.scope == "store":
            system, user = STORE_SYSTEM, _store_user(context, question)
        else:
            system, user = POLICIES_SYSTEM, _policies_user(context, question)
        messages: List[dict] = [{"role": "system", "content": system}]  # scope rules
        if summary.strip():  # compressed older turns
            messages.append(
                {"role": "system", "content": "Summary of the earlier conversation: " + summary.strip()}
            )
        messages.extend(_turns(history))  # recent verbatim turns
        messages.append({"role": "user", "content": user})  # context + question
        return messages


# ---------------------------------------------------------------------------
# Summarisation (used by the default generator adapter)
# ---------------------------------------------------------------------------

SUMMARY_SYSTEM = """Compress the conversation below into a short summary that keeps the
reader's goal, the books discussed, and any decisions. Reply with the summary only."""


def summary_messages(existing_summary: str, turns: Sequence[ChatTurn]) -> List[dict]:
    parts: List[str] = []  # conversation body
    if existing_summary.strip():  # keep what is already compressed
        parts.append("EXISTING SUMMARY:\n" + existing_summary.strip())
    parts.extend(f"{turn.role.upper()}: {turn.content}" for turn in turns)  # new turns
    return [
        {"role": "system", "content": SUMMARY_SYSTEM},
        {"role": "user", "content": "\n".join(parts) or "(empty conversation)"},
    ]


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _turns(history: Sequence[ChatTurn]) -> List[dict]:  # ChatTurn -> chat messages
    return [{"role": turn.role, "content": turn.content} for turn in history]


def _format_shown(shown_books: Sequence[BookCard]) -> str:  # numbered ids for the planner
    if not shown_books:
        return "(none)"
    return "\n".join(
        f"{index}. id={card.book_id} | {card.title}"
        for index, card in enumerate(shown_books[:10], 1)
    )


def _book_header(book: BookInfo) -> str:  # one-line metadata header
    parts = [book.title or f"Book {book.book_id}"]  # title first
    if book.authors:
        parts.append("by " + ", ".join(book.authors))
    if book.topics:
        parts.append("topics: " + ", ".join(book.topics[:5]))
    if book.average_rating is not None:
        rating = f"rating: {book.average_rating:.1f}/5"  # score
        if book.num_ratings:
            rating += f" ({book.num_ratings} ratings)"  # social proof
        parts.append(rating)
    if book.price is not None:
        parts.append(f"price: ${book.price:.2f}")  # public.books.price
    if book.num_pages:
        parts.append(f"pages: {book.num_pages}")  # public.books.num_pages
    if book.is_available is not None:  # optional column: omit when unknown
        parts.append("in stock" if book.is_available else "out of stock")  # availability
    return " | ".join(parts)


def _chapter_outline_text(book: BookInfo) -> str:
    if not book.chapters:
        return ""

    return "\n".join(
        f"- {chapter}"
        for chapter in book.chapters
    )


def _book_user(
    context: RetrievalContext,
    question: str,
    limit: int,
) -> str:

    lines: List[str] = []

    if context.book is not None:
        lines.append(
            "BOOK METADATA:\n" + _book_header(context.book)
        )

        outline = _chapter_outline_text(context.book)

        if outline:
            lines.append(
                "CHAPTER OUTLINE:\n" + outline
            )

    passage_blocks = []
    used = 0

    for scored in context.chunks:

        if scored.chunk.is_metadata:
            continue

        passage_text = " ".join(
            scored.chunk.text.split()
        )

        block = (
            f"[Retrieved passage | "
            f"Source ID: {scored.chunk.chunk_id}]\n"
            f"{passage_text}"
        )

        if used + len(block) > limit:
            break

        passage_blocks.append(block)
        used += len(block)

    if passage_blocks:
        lines.append(
            "RETRIEVED BOOK PASSAGES:\n"
            + "\n\n".join(passage_blocks)
        )

    if context.notes:
        lines.append(
            "NOTES:\n" + "\n".join(context.notes)
        )

    return (
        "\n\n".join(lines)
        + "\n\nQUESTION:\n"
        + question
    )


def _card_line(index: int, card: BookCard) -> str:  # one catalog card as prompt text
    parts = [f"{index}. [{card.book_id}] {card.title}"]  # id + title
    if card.authors:
        parts.append("by " + ", ".join(card.authors))
    if card.topics:
        parts.append("topics: " + ", ".join(card.topics[:4]))
    if card.average_rating is not None:
        parts.append(f"rating: {card.average_rating:.1f}/5")  # MV rating
    if card.num_ratings:
        parts.append(f"({card.num_ratings} ratings)")  # optional column
    if card.price is not None:
        parts.append(f"price: ${card.price:.2f}")  # optional column
    if card.num_pages:
        parts.append(f"pages: {card.num_pages}")  # optional column
    if card.is_available is not None:  # optional column: omit when unknown
        parts.append("in stock" if card.is_available else "out of stock")
    if card.description:
        parts.append("description: " + " ".join(card.description.split())[:300])
    return " | ".join(parts)


def _store_user(context: RetrievalContext, question: str) -> str:  # store scope
    books = "\n".join(  # one line per card
        _card_line(index, card) for index, card in enumerate(context.books, 1)
    )
    limitations = "; ".join(context.notes) if context.notes else "(none)"  # honest gaps
    return (
        "BOOKS:\n"
        + (books or "(no books matched)")
        + "\n\nLIMITATIONS:\n"
        + limitations
        + "\n\nQUESTION:\n"
        + question
    )


def _policies_user(context: RetrievalContext, question: str) -> str:  # policies scope
    text = context.chunks[0].chunk.text if context.chunks else "(no policy document configured)"
    return "STORE POLICIES:\n" + text + "\n\nQUESTION:\n" + question