
import torch
from transformers import pipeline

MODEL_NAME = "abacusai/Smaug-Toxicity-Perspective"

device = 0 if torch.cuda.is_available() else -1

threat_classifier = pipeline(
    "text-classification",
    model=MODEL_NAME,
    device=device,
    top_k=None
)


def detect_threat(comment: str) -> dict:
    if not isinstance(comment, str) or not comment.strip():
        return {"is_threat": False, "threat_score": 0.0}

    results = threat_classifier(comment, truncation=True)[0]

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
