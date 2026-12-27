import threading

MODEL_NAME = "abacusai/Smaug-Toxicity-Perspective"

_classifier = None
_classifier_lock = threading.Lock()


def _get_classifier():
    """Load the threat classifier once, on first use."""
    global _classifier
    if _classifier is not None:
        return _classifier

    with _classifier_lock:
        if _classifier is not None:
            return _classifier

        import torch
        from transformers import pipeline

        device = 0 if torch.cuda.is_available() else -1
        _classifier = pipeline(
            "text-classification",
            model=MODEL_NAME,
            device=device,
            top_k=None
        )
        return _classifier


def detect_threat(comment: str) -> dict:
    if not isinstance(comment, str) or not comment.strip():
        return {"is_threat": False, "threat_score": 0.0}

    results = _get_classifier()(comment, truncation=True)[0]

    threat_score = next(
        (
            item["score"]
            for item in results
            if item["label"].upper() == "THREAT"
        ),
        0.0
    )

    return {
        "is_threat": threat_score >= 0.50,
        "threat_score": threat_score
    }
