
from transformers import pipeline
import torch

MODEL_NAME = "abacusai/Smaug-Toxicity-Perspective"

device = 0 if torch.cuda.is_available() else -1

print("Loading Threat Detection Model...")

classifier = pipeline(
    "text-classification",
    model=MODEL_NAME,
    device=device,
    top_k=None
)

comments = [
    "I will find you and hurt you for what you said.",
    "I'll make you regret what you did.",
    "هأذيك وهخليك تندم.",
    "هجيبك وهنتقم منك.",
    "I disagree with your opinion."
]

for comment in comments:
    results = classifier(comment, truncation=True)[0]
    threat_score = next(
        (item["score"] for item in results
         if item["label"].upper() == "THREAT"),
        0.0
    )

    print("\nComment:", comment)
    print("Threat Score:", round(threat_score, 4))
