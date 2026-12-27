
import torch
from transformers import pipeline
from datasets.evaluation_dataset import evaluation_data

# Model names
EA_HS_MODEL = "KSvendsen/EA-HS"
MARBERT_MODEL = (
    "IbrahimAmin/marbertv2-finetuned-egyptian-hate-speech-detection"
)

device = 0 if torch.cuda.is_available() else -1

print("Loading EA-HS...")
ea_classifier = pipeline(
    "text-classification",
    model=EA_HS_MODEL,
    tokenizer=EA_HS_MODEL,
    device=device,
    top_k=None
)

print("Loading MARBERT...")
marbert_classifier = pipeline(
    "text-classification",
    model=MARBERT_MODEL,
    tokenizer=MARBERT_MODEL,
    device=device,
    top_k=None
)

print("\nStarting Model Comparison...\n")

for index, item in enumerate(evaluation_data, start=1):

    comment = item["comment"]

    ea_results = ea_classifier(comment, truncation=True)[0]
    marbert_results = marbert_classifier(comment, truncation=True)[0]

    ea_scores = {
        result["label"]: result["score"]
        for result in ea_results
    }

    marbert_scores = {
        result["label"]: result["score"]
        for result in marbert_results
    }

    print("=" * 60)
    print(f"Test #{index}")
    print("Category:", item["category"])
    print("Comment:", comment)
    print("Expected:", item["expected"])

    print("\nEA-HS:")
    for label, score in sorted(
        ea_scores.items(),
        key=lambda x: x[1],
        reverse=True
    ):
        print(f"  {label}: {score:.4f}")

    print("\nMARBERT:")
    for label, score in sorted(
        marbert_scores.items(),
        key=lambda x: x[1],
        reverse=True
    ):
        print(f"  {label}: {score:.4f}")

print("\nComparison completed!")

