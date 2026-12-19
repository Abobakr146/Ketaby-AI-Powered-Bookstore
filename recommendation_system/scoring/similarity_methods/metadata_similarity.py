# Formula (weighted overlap, decided over metadata/semantic-similarity
# design, not Jaccard): matched_count / len(candidate_items).
# This answers "what fraction of the BOOK's own attributes match the
# reference set?" rather than "what fraction of the combined/unique
# attributes across both sets match?" (which is what Jaccard would
# measure). A book with very few topics is not penalized for having
# few topics — a single matching topic out of one gives a full 1.0

from typing import List


def metadata_similarity(reference_items: List[str], candidate_items: List[str]) -> float:
    """
    Compare a reference set of attribute values (e.g. the user's
    preferred_topics, or the topics of a book the user interacted
    with) against a candidate book's own attribute values (e.g.
    candidate_book.topics). Works identically for topics or authors —
    the caller decides which attribute to pass in.

    Matching is case-insensitive and whitespace-trimmed, but otherwise
    exact. Author-name consistency (e.g. "J.K. Rowling" vs "JK Rowling")
    is relied upon from the backend's data, not handled here.

    Returns a score in [0, 1]. Returns 0.0 if candidate_items is
    empty (a book with no listed topics/authors can't match
    anything) — note this is a *similarity* result of 0.0, not a
    missing-signal indicator; whether "the book has no metadata at
    all" should be treated as a missing signal is a decision for the
    calling signal (preference.py / behavioral.py), not this function.
    """
    if not candidate_items:
        return 0.0

    # Normalize both sides the same way before comparing, so "AI" and
    # " ai " are treated as the same value.
    normalized_reference = {item.strip().lower() for item in reference_items}
    normalized_candidate = [item.strip().lower() for item in candidate_items]

    matched_count = sum(1 for item in normalized_candidate if item in normalized_reference)

    return matched_count / len(normalized_candidate)


def jaccard_similarity(
    reference_items: List[str],
    candidate_items: List[str],
) -> float:
    """
    Calculate Jaccard similarity between two metadata lists.
    Matching is case-insensitive and whitespace-trimmed.
    Jaccard = intersection size / union size.
    Returns 0.0 when both lists are empty.
    """
    normalized_reference = {
        item.strip().lower() for item in reference_items
    }
    normalized_candidate = {
        item.strip().lower() for item in candidate_items
    }

    union = normalized_reference | normalized_candidate

    if not union:
        return 0.0

    intersection = normalized_reference & normalized_candidate

    return len(intersection) / len(union)


def get_matched_items(reference_items: List[str], candidate_items: List[str]) -> List[str]:
    """
    Return the actual matching values (not a score) — used by
    why_recommended.py to populate evidence fields like
    matched_topics/matched_authors, where the SCORE isn't what's
    needed, the specific overlapping names are. Preserves
    candidate_items' original casing/formatting in the result (only
    the comparison itself is case-insensitive), since these values
    are shown to the user, not computed on further.
    """
    normalized_reference = {item.strip().lower() for item in reference_items}
    return [item for item in candidate_items if item.strip().lower() in normalized_reference]