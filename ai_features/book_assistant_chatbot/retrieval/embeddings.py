"""Query embeddings for the two vector columns stored in Postgres."""  # only the question is embedded

from dataclasses import dataclass  # immutable model spec
from functools import lru_cache  # load each model once per process
from typing import Dict, List, Protocol  # typing


class EmbeddingError(Exception):  # missing package/model; retriever degrades
    """The embedding model is missing, unknown, or failed to load."""


@dataclass(frozen=True)  # immutable registry entry
class ModelSpec:  # everything retrieval needs about one model
    name: str  # short name for logs
    hf_id: str  # id passed to SentenceTransformer()
    dimension: int  # vector size
    vector_column: str  # column in vector_schema.book_vectors


_MODELS: Dict[str, ModelSpec] = {  # registry keyed by lowercase short name
    "all-minilm-l6-v2": ModelSpec(  # default: matches semantic_search.MODEL_NAME
        name="all-MiniLM-L6-v2",
        hf_id="sentence-transformers/all-MiniLM-L6-v2",
        dimension=384,  # matches embedding_minilm
        vector_column="embedding_minilm",
    ),
    "all-mpnet-base-v2": ModelSpec(  # optional, for comparison
        name="all-mpnet-base-v2",
        hf_id="sentence-transformers/all-mpnet-base-v2",
        dimension=768,  # matches embedding_mpnet
        vector_column="embedding_mpnet",
    ),
}

SUPPORTED_MODELS = tuple(_MODELS)  # for error messages


def resolve_model(name: str) -> ModelSpec:  # normalize + look up
    key = (name or "").strip().lower()  # tolerate None/spaces/case
    if key.startswith("sentence-transformers/"):  # accept full HF ids
        key = key[len("sentence-transformers/"):]  # strip org prefix
    spec = _MODELS.get(key)  # exact lookup
    if spec is None:  # unknown model = config bug
        raise ValueError(f"Unknown embedding model {name!r}. Supported: {SUPPORTED_MODELS}")
    return spec  # validated spec


class EmbeddingProvider(Protocol):  # minimal interface for tests
    dimension: int  # vector size
    def embed(self, text: str) -> List[float]: ...  # text -> vector


class SentenceTransformerEmbedder:  # local model implementation
    def __init__(self, spec: ModelSpec) -> None:  # spec from the registry
        try:
            from sentence_transformers import SentenceTransformer  # lazy heavy import
        except ImportError as exc:  # not installed
            raise EmbeddingError(
                "The 'sentence-transformers' package is required: pip install sentence-transformers"
            ) from exc
        try:
            self._model = SentenceTransformer(spec.hf_id)  # load/download
        except Exception as exc:  # network/disk/version issue
            raise EmbeddingError(f"Could not load embedding model {spec.hf_id!r}: {exc}") from exc
        self.spec = spec  # keep for debugging
        self.dimension = spec.dimension  # trust the registry

    def embed(self, text: str) -> List[float]:  # encode one question
        vector = self._model.encode(  # sentence-transformers API
            text,
            normalize_embeddings=True,  # same setting as semantic_search
            convert_to_numpy=True,  # avoids an intermediate list
        )
        return [float(value) for value in vector]  # JSON-friendly floats


@lru_cache(maxsize=2)  # at most two models
def get_embedder(model_name: str) -> SentenceTransformerEmbedder:  # cached factory
    return SentenceTransformerEmbedder(resolve_model(model_name))  # resolve + load