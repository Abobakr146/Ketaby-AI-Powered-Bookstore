# # This file answers one question: "how similar are these two books?"
# # combining metadata and semantic similarity the same way everywhere it's needed.
# # Both behavioral.py and mmr.py call this file.
# # in behavioral.py: comparing a candidate against books the user interacted with
# # in mmr.py: for diversity re-ranking — how similar is a candidate to books already selected

# from typing import Dict

# from config.recommendation_config import RecommendationConfig
# from ai_features.schemas.book import Book
# from scoring.normalization import redistribute_weights
# from scoring.similarity_methods.metadata_similarity import metadata_similarity
# from scoring.similarity_methods.semantic_similarity import semantic_similarity


# def book_similarity(book_a: Book, book_b: Book, config: RecommendationConfig) -> float:
#     metadata_sim = metadata_similarity(book_a.topics, book_b.topics)
#     semantic_sim = semantic_similarity(book_a.embedding_representation, book_b.embedding_representation)

#     scores: Dict[str, float] = {"metadata": metadata_sim}
#     if semantic_sim is not None:
#         scores["semantic"] = semantic_sim

#     alpha = config.behavioral_metadata_semantic_alpha
#     relative_weights = {"metadata": alpha, "semantic": 1 - alpha}
#     normalized_weights = redistribute_weights(relative_weights, scores.keys())

#     return sum(normalized_weights[key] * scores[key] for key in normalized_weights)


# after adding related subjects:

from typing import Dict, Optional, TypedDict

from config.recommendation_config import RecommendationConfig
from ai_features.schemas.book import Book
from scoring.normalization import redistribute_weights
from scoring.similarity_methods.metadata_similarity import metadata_similarity
from scoring.similarity_methods.semantic_similarity import semantic_similarity


class BookSimilarityComponents(TypedDict):
    metadata_similarity: float
    semantic_similarity: Optional[float]
    combined_similarity: float


# def get_book_similarity_components(
#     book_a: Book,
#     book_b: Book,
#     config: RecommendationConfig,
# ) -> BookSimilarityComponents:
#     """
#     Calculate the individual and combined similarity components
#     between two books.

#     Topics and related_subjects have equal importance within
#     metadata similarity.
#     """

#     topics_sim = metadata_similarity(book_a.topics, book_b.topics)

#     related_subjects_sim = metadata_similarity(
#         book_a.related_subjects,
#         book_b.related_subjects,
#     )

#     # Both metadata components have equal importance.
#     metadata_sim = (topics_sim + related_subjects_sim) / 2

#     semantic_sim = semantic_similarity(
#         book_a.embedding_representation,
#         book_b.embedding_representation,
#     )

#     scores: Dict[str, float] = {"metadata": metadata_sim}

#     if semantic_sim is not None:
#         scores["semantic"] = semantic_sim

#     # Redistribute weights if semantic similarity is unavailable.
#     alpha = config.behavioral_metadata_semantic_alpha
#     relative_weights = {
#         "metadata": alpha,
#         "semantic": 1 - alpha,
#     }
#     normalized_weights = redistribute_weights(relative_weights, scores.keys())

#     combined_sim = sum(
#         normalized_weights[key] * scores[key]
#         for key in normalized_weights
#     )

#     return {
#         "metadata_similarity": metadata_sim,
#         "semantic_similarity": semantic_sim,
#         "combined_similarity": combined_sim,
#     }


# def book_similarity(
#     book_a: Book,
#     book_b: Book,
#     config: RecommendationConfig,
# ) -> float:
#     """
#     Return the combined similarity between two books.
#     """

#     components = get_book_similarity_components(book_a, book_b, config)

#     return components["combined_similarity"]


########## new
# A sentinel distinguishes "caller did not supply a semantic score"
# from "caller supplied None because the score is genuinely missing".
_UNSET = object()


def get_book_similarity_components(
    book_a: Book,
    book_b: Book,
    config: RecommendationConfig,
    semantic_override=_UNSET,
) -> BookSimilarityComponents:
    """
    Calculate the individual and combined similarity components
    between two books.

    `semantic_override` lets a retrieval-backed caller inject the
    already-computed semantic score instead of recomputing it. Passing
    None means "semantic is missing", which redistributes its weight —
    exactly like the numpy path. Omitting it keeps the old behaviour.
    """
    topics_sim = metadata_similarity(book_a.topics, book_b.topics)

    related_subjects_sim = metadata_similarity(
        book_a.related_subjects,
        book_b.related_subjects,
    )

    # Both metadata components have equal importance.
    metadata_sim = (topics_sim + related_subjects_sim) / 2

    if semantic_override is _UNSET:
        semantic_sim = semantic_similarity(
            book_a.embedding_representation,
            book_b.embedding_representation,
        )
    else:
        semantic_sim = semantic_override

    scores: Dict[str, float] = {"metadata": metadata_sim}

    if semantic_sim is not None:
        scores["semantic"] = semantic_sim

    # Redistribute weights if semantic similarity is unavailable.
    alpha = config.behavioral_metadata_semantic_alpha
    relative_weights = {
        "metadata": alpha,
        "semantic": 1 - alpha,
    }
    normalized_weights = redistribute_weights(relative_weights, scores.keys())

    combined_sim = sum(
        normalized_weights[key] * scores[key]
        for key in normalized_weights
    )

    return {
        "metadata_similarity": metadata_sim,
        "semantic_similarity": semantic_sim,
        "combined_similarity": combined_sim,
    }


def book_similarity(
    book_a: Book,
    book_b: Book,
    config: RecommendationConfig,
    semantic_override=_UNSET,
) -> float:
    """
    Return the combined similarity between two books.
    """
    components = get_book_similarity_components(
        book_a, book_b, config, semantic_override=semantic_override
    )

    return components["combined_similarity"]
################