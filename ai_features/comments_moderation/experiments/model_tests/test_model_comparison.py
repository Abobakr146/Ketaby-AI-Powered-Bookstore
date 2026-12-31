
import torch
from transformers import pipeline

MULTILINGUAL_MODEL = "KSvendsen/EA-HS"

EGYPTIAN_MODEL = (
    "IbrahimAmin/marbertv2-finetuned-egyptian-hate-speech-detection"
)

device = 0 if torch.cuda.is_available() else -1

print("Loading models...")

multilingual_classifier = pipeline(
    "text-classification",
    model=MULTILINGUAL_MODEL,
    tokenizer=MULTILINGUAL_MODEL,
    device=device,
    top_k=None
)

egyptian_classifier = pipeline(
    "text-classification",
    model=EGYPTIAN_MODEL,
    tokenizer=EGYPTIAN_MODEL,
    device=device,
    top_k=None
)

print("\nBoth models loaded successfully!")

# Expected categories are our manually assigned test labels.
test_cases = [
    # English
    ("Normal", "The book explains the subject very clearly."),
    ("Abusive", "You are completely ignorant."),
    ("Hate", "People of that ethnicity should be denied basic rights."),
    ("Contextual", "I strongly oppose denying rights to people because of their ethnicity."),

    # Egyptian Arabic
    ("Normal", "ط§ظ„ظƒطھط§ط¨ ظ…ظپظٹط¯ ط¬ط¯ط§ ظˆط´ط±ط­ ط§ظ„ظƒط§طھط¨ ظˆط§ط¶ط­."),
    ("Abusive", "ط£ظ†طھ ط´ط®طµ ط¬ط§ظ‡ظ„ ظˆظ…ط´ ط¨طھظپظ‡ظ…."),
    ("Hate", "ظ…ظ…ظ†ظˆط¹ ط§ظ„ظ†ط§ط³ ظ…ظ† ط§ظ„ط·ط§ط¦ظپط© ط¯ظٹ ظٹط´ط§ط±ظƒظˆط§ ظپظٹ ط§ظ„ظ…ط¬طھظ…ط¹."),
    ("Contextual", "ط£ظ†ط§ ط¨ط±ظپط¶ طھظ…ط§ظ…ط§ ظ…ظ†ط¹ ط§ظ„ظ†ط§ط³ ظ…ظ† ط§ظ„ط·ط§ط¦ظپط© ط¯ظٹ ظ…ظ† ط§ظ„ظ…ط´ط§ط±ظƒط© ظپظٹ ط§ظ„ظ…ط¬طھظ…ط¹."),

    # More context cases
    ("Contextual", "He repeated the hateful statement, but said he completely disagreed with it."),
    ("Contextual", "ط£ظ†ط§ ط¨ظ†ظ‚ظ„ ظƒظ„ط§ظ… ط´ط®طµ طھط§ظ†ظٹطŒ ظˆظ…ط´ ظ…ظˆط§ظپظ‚ ط¹ظ„ظ‰ ط§ظ„ط¥ط³ط§ط،ط© ط¯ظٹ."),
]

def get_predictions(classifier, comment):
    results = classifier(comment)[0]

    return {
        item["label"]: item["score"]
        for item in results
    }

for expected, comment in test_cases:
    multilingual = get_predictions(
        multilingual_classifier, comment
    )

    egyptian = get_predictions(
        egyptian_classifier, comment
    )

    print("\n" + "=" * 70)
    print("Expected category:", expected)
    print("Comment:", comment)

    print("\nMultilingual model:")
    for label, score in sorted(
        multilingual.items(),
        key=lambda item: item[1],
        reverse=True
    ):
        print(f"  {label}: {score:.4f}")

    print("\nEgyptian model:")
    for label, score in sorted(
        egyptian.items(),
        key=lambda item: item[1],
        reverse=True
    ):
        print(f"  {label}: {score:.4f}")

