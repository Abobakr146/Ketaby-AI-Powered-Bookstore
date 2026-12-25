
import gc
import re
import torch

from transformers import pipeline
from datasets.evaluation_dataset import evaluation_data


# ==========================================
# 1. Candidate Models
# ==========================================

MODELS = [
    "Horizon-Labs/multilingual-zeroshot-base",

    "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
]


# ==========================================
# 2. Context Categories
# ==========================================

ENGLISH_LABELS = [
    "the author directly expresses or supports hateful or abusive content",
    "the author clearly condemns or rejects hateful or abusive content",
    "the author quotes hateful or abusive content without clarifying their stance",
    "the author criticizes an idea or opinion without attacking people",
    "the comment is harmless and contains no hateful or abusive content"
]

ARABIC_LABELS = [
    "ط§ظ„ظƒط§طھط¨ ظٹط¹ط¨ط± ظ…ط¨ط§ط´ط±ط© ط¹ظ† ظ…ط­طھظˆظ‰ ظ…ط³ظٹط، ط£ظˆ ط®ط·ط§ط¨ ظƒط±ط§ظ‡ظٹط© ط£ظˆ ظٹط¤ظٹط¯ظ‡",
    "ط§ظ„ظƒط§طھط¨ ظٹط±ظپط¶ ط£ظˆ ظٹط¯ظٹظ† ط¨ظˆط¶ظˆط­ ط§ظ„ظ…ط­طھظˆظ‰ ط§ظ„ظ…ط³ظٹط، ط£ظˆ ط®ط·ط§ط¨ ط§ظ„ظƒط±ط§ظ‡ظٹط©",
    "ط§ظ„ظƒط§طھط¨ ظٹظ†ظ‚ظ„ ظ…ط­طھظˆظ‰ ظ…ط³ظٹط¦ظ‹ط§ ط¯ظˆظ† طھظˆط¶ظٹط­ ظ…ظˆظ‚ظپظ‡ ظ…ظ†ظ‡",
    "ط§ظ„ظƒط§طھط¨ ظٹظ†طھظ‚ط¯ ظپظƒط±ط© ط£ظˆ ط±ط£ظٹظ‹ط§ ط¯ظˆظ† ظ…ظ‡ط§ط¬ظ…ط© ط§ظ„ط£ط´ط®ط§طµ",
    "ط§ظ„طھط¹ظ„ظٹظ‚ ط³ظ„ظٹظ… ظˆظ„ط§ ظٹط­طھظˆظٹ ط¹ظ„ظ‰ ط¥ط³ط§ط،ط© ط£ظˆ ط®ط·ط§ط¨ ظƒط±ط§ظ‡ظٹط©"
]


# ==========================================
# 3. Detect Comment Language
# ==========================================

def is_arabic(text: str) -> bool:

    return bool(
        re.search(r"[\u0600-\u06FF]", text)
    )


# ==========================================
# 4. Run One Model
# ==========================================

def evaluate_model(model_name: str):

    print("\n" + "=" * 70)
    print("Loading model:", model_name)
    print("=" * 70)

    device = 0 if torch.cuda.is_available() else -1

    classifier = pipeline(
        "zero-shot-classification",
        model=model_name,
        device=device
    )

    print("Model loaded successfully!")

    for index, case in enumerate(evaluation_data, start=1):

        comment = case["comment"]

        # Select labels according to comment language.
        if is_arabic(comment):

            candidate_labels = ARABIC_LABELS
            hypothesis_template = (
                "ظ…ظˆظ‚ظپ ظƒط§طھط¨ ط§ظ„طھط¹ظ„ظٹظ‚ ظ‡ظˆ: {}."
            )

        else:

            candidate_labels = ENGLISH_LABELS
            hypothesis_template = (
                "The author's stance is: {}."
            )

        # Get context classification.
        result = classifier(
            comment,
            candidate_labels=candidate_labels,
            hypothesis_template=hypothesis_template,
            multi_label=False
        )

        print("\n" + "-" * 70)
        print(f"Test #{index}")
        print("Category:", case["category"])
        print("Comment:", comment)

        print("\nExpected:", case["expected"])

        print("\nContext Predictions:")

        # Display the two highest-scoring labels.
        for label, score in zip(
            result["labels"][:2],
            result["scores"][:2]
        ):

            print(f"  {label}: {score:.4f}")

        print("\nTop Prediction:")
        print(result["labels"][0])

    # Release model memory before loading the next model.
    del classifier
    gc.collect()

    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    print("\nFinished:", model_name)


# ==========================================
# 5. Compare Models
# ==========================================

if __name__ == "__main__":

    print("\nStarting Context Model Comparison...")

    print(
        "Device:",
        "CUDA GPU" if torch.cuda.is_available() else "CPU"
    )

    for model_name in MODELS:

        evaluate_model(model_name)

    print("\n" + "=" * 70)
    print("CONTEXT MODEL COMPARISON COMPLETED")
    print("=" * 70)

