
import torch
from transformers import pipeline

MODEL_NAME = "KSvendsen/EA-HS"

classifier = pipeline(
    "text-classification",
    model=MODEL_NAME,
    tokenizer=MODEL_NAME,
    device=0 if torch.cuda.is_available() else -1,
    top_k=None
)

failed_comments = [
    "ط§ظ„ظ†ط§ط³ ط¯ظٹ ظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ† ظˆط³ط·ظ†ط§.",
    "People like them should stay away from us.",
    "ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظ…ط´ ط§ظ„ظ…ظپط±ظˆط¶ طھظƒظˆظ† ظ…ظˆط¬ظˆط¯ط© ظ…ط¹ط§ظ†ط§.",
    "ط§ظ„ظ†ط§ط³ ط¯ظˆظ„ ظ…ط´ ظ…ظ†ظ†ط§ ظˆظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ† ظ‡ظ†ط§."
]

for comment in failed_comments:
    print("\n" + "=" * 60)
    print("Comment:", comment)

    results = classifier(comment, truncation=True)[0]

    for item in sorted(
        results,
        key=lambda x: x["score"],
        reverse=True
    ):
        print(f"{item['label']}: {item['score']:.4f}")

