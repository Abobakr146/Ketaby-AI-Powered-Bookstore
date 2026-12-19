#new
from dataclasses import dataclass
from typing import List, Optional, Protocol, Sequence


@dataclass(frozen=True)
class RetrievalHit:
    """One retrieved book and how similar it is to the query."""

    book_id: str
    score: float


class CandidateRetriever(Protocol):
    """Read-only neighbour search over the book catalog."""

    def search_by_book(
        self,
        book_id: str,
        k: int,
        *,
        book_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievalHit]:
        """Books most similar to `book_id`, excluding `book_id` itself.

        When `book_ids` is not None, the top-k is chosen only among
        those books: the eligibility filter runs before LIMIT.
        """
        ...

    def search_by_embedding(
        self,
        embedding: Sequence[float],
        k: int,
        *,
        book_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievalHit]:
        """Books most similar to an arbitrary query vector.

        When `book_ids` is not None, the top-k is chosen only among
        those books.
        """
        ...