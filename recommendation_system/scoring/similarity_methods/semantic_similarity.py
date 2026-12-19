# This file computes semantic similarity between two embeddings.
# Like metadata_similarity.py, it is SHARED between
# scoring/behavioral.py and scoring/preference.py:
#   - behavioral.py: compares a candidate book's embedding with the
#     embedding of a book the user interacted with.
#   - preference.py: compares a candidate book's embedding with each
#     of the user's goal embeddings.
#
# Embeddings come from the database (Book.embedding_representation and
# User.goals_embeddings). This module does NOT generate embeddings; it
# only compares vectors that are already available.
#
# The engine currently calls semantic_similarity() once per pair.
# semantic_similarity_to_matrix() is an optional helper for a future
# vectorized refactor of behavioral.py / mmr.py when the catalog grows.

import logging
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)


def semantic_similarity(
    reference_embedding: Optional[List[float]],
    candidate_embedding: Optional[List[float]],
) -> Optional[float]:
    """
    Return the cosine similarity between two embeddings, in [0, 1].

    Why cosine: it measures the angle between vectors, so it does not
    depend on their magnitude. That is the standard choice for text
    embeddings, and it works whether the stored vectors are already
    normalized or not.

    Missing data is NOT the same as low similarity:
      - None / empty embedding      -> return None (missing signal)
      - dimension mismatch          -> return None (bad data / mixed models)
      - zero-norm vector            -> return None (cannot compute an angle)
      - NaN / infinity              -> return None (corrupted data)

    Returning None lets the callers (book_similarity and
    preference._compute_goals_score) drop the semantic component and
    redistribute its weight, instead of unfairly scoring the pair 0.0.

    A negative cosine is clamped to 0.0 because the scoring pipeline
    expects similarities in [0, 1]; negative means "not similar", not
    "worse than nothing".
    """
    # A missing embedding means we simply cannot compare this pair yet.
    # Do not treat it as 0.0: that would punish a book (or a user goal)
    # that has no embedding yet, which is a data-availability problem,
    # not a relevance problem.
    if not reference_embedding or not candidate_embedding:
        return None

    # Different dimensions mean the two vectors were produced by
    # different embedding models (or one of them is corrupted). Cosine
    # similarity is undefined in that case, so report a missing signal
    # and leave a warning for debugging.
    if len(reference_embedding) != len(candidate_embedding):
        logger.warning(
            "Embedding dimension mismatch: %d vs %d",
            len(reference_embedding),
            len(candidate_embedding),
        )
        return None

    # Convert to numpy float64 once. If the stored values are not
    # numeric (e.g. a JSON string slipped through the loader), treat
    # the embedding as missing instead of raising.
    try:
        reference = np.asarray(reference_embedding, dtype=np.float64)
        candidate = np.asarray(candidate_embedding, dtype=np.float64)
    except (TypeError, ValueError):
        logger.warning("Embedding contains non-numeric values; treating as missing.")
        return None

    # NaN/inf values coming from the database would silently corrupt
    # the score, so reject them before doing any arithmetic.
    if not np.all(np.isfinite(reference)) or not np.all(np.isfinite(candidate)):
        logger.warning("Embedding contains non-finite values; treating as missing.")
        return None

    # Cosine similarity = dot(a, b) / (||a|| * ||b||).
    reference_norm = float(np.linalg.norm(reference))
    candidate_norm = float(np.linalg.norm(candidate))

    # A zero vector has no direction, so the angle (and therefore the
    # cosine) is undefined. Treat it as missing data.
    if reference_norm == 0.0 or candidate_norm == 0.0:
        return None

    cosine = float(np.dot(reference, candidate) / (reference_norm * candidate_norm))

    # The rest of the system works on a [0, 1] similarity scale.
    # Cosine can be negative for opposite vectors; clamp it to 0.0
    # so a "very different" pair never becomes a negative score.
    return max(0.0, min(1.0, cosine))


def semantic_similarity_to_matrix(
    query_embedding: List[float],
    candidate_matrix: np.ndarray,
) -> Optional[np.ndarray]:
    """
    Optional batch helper: cosine similarity between ONE query vector
    and MANY candidate vectors at once.

    Parameters
    ----------
    query_embedding:
        Shape (D,).
    candidate_matrix:
        Shape (N, D); row i is one candidate's embedding.

    Returns
    -------
    A float64 array of shape (N,), or None if the inputs are invalid.
    Invalid/zero-norm candidate rows get 0.0.

    This is not used by the engine yet. It is here for a future
    vectorized refactor of behavioral.py / mmr.py, where scoring all
    candidates in one numpy call is much faster than looping per pair.
    """
    if not query_embedding or candidate_matrix is None:
        return None

    query = np.asarray(query_embedding, dtype=np.float64)
    candidates = np.asarray(candidate_matrix, dtype=np.float64)

    if candidates.ndim != 2 or candidates.shape[1] != query.shape[0]:
        logger.warning(
            "Batch embedding shape mismatch: query=%s candidates=%s",
            query.shape,
            candidates.shape,
        )
        return None

    if not np.all(np.isfinite(query)) or not np.all(np.isfinite(candidates)):
        logger.warning("Batch contains non-finite embedding values.")
        return None

    query_norm = float(np.linalg.norm(query))
    if query_norm == 0.0:
        return None

    candidate_norms = np.linalg.norm(candidates, axis=1)
    valid = candidate_norms > 0.0

    if not np.any(valid):
        return None

    similarities = np.zeros(candidates.shape[0], dtype=np.float64)
    similarities[valid] = (
        candidates[valid] @ query
    ) / (candidate_norms[valid] * query_norm)

    return np.clip(similarities, 0.0, 1.0)