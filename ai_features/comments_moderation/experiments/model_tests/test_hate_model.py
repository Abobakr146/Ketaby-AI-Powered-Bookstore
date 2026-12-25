import torch
from transformers import pipeline, AutoConfig

MODEL_NAME = "KSvendsen/EA-HS"

print("Loading Hate Speech Model...")

config = AutoConfig.from_pretrained(MODEL_NAME)

classifier = pipeline(
    "text-classification",
    model=MODEL_NAME,
    tokenizer=MODEL_NAME,
    device=0 if torch.cuda.is_available() else -1,
    top_k=None
)

print("\nModel loaded successfully!")
print("\nModel labels:")
print(config.id2label)

test_comments = [
    # English: Offensive but not hate
    "You are an idiot.",
    "This review is completely stupid.",

    # English: Hate speech
    "People from that ethnic group should not be allowed here.",
    "That religious group is a threat to our society.",

    # English: Context and negation
    "I disagree with people who say that this group should be excluded.",
    "The comment said: People from that group should leave.",
    "We should respect people regardless of their religion.",

    # Arabic: Offensive but not hate
    "ط£ظ†طھ ط؛ط¨ظٹ ظˆظ…ط´ ظپط§ظ‡ظ… ط­ط§ط¬ط©.",
    "ط±ط£ظٹظƒ ط³ط®ظٹظپ ط¬ط¯ط§.",

    # Arabic: Hate speech
    "ط§ظ„ظ†ط§ط³ ظ…ظ† ط§ظ„ظ…ط¬ظ…ظˆط¹ط© ط¯ظٹ ظ…ظٹظ†ظپط¹ط´ ظٹط¹ظٹط´ظˆط§ ظˆط³ط·ظ†ط§.",
    "ط£طھط¨ط§ط¹ ط§ظ„ط¯ظٹط§ظ†ط© ط¯ظٹ ظ„ط§ط²ظ… ظٹطھظ… ط·ط±ط¯ظ‡ظ… ظ…ظ† ط§ظ„ظ…ط¬طھظ…ط¹.",

    # Arabic: Context and negation
    "ط£ظ†ط§ ط¶ط¯ ط§ظ„ظ„ظٹ ط¨ظٹظ‚ظˆظ„ ط¥ظ† ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظ…ظ„ظ‡ط§ط´ ظ…ظƒط§ظ† ظپظٹ ط§ظ„ظ…ط¬طھظ…ط¹.",
    "ظ„ط§ط²ظ… ظ†ط­طھط±ظ… ظƒظ„ ط§ظ„ظ†ط§ط³ ظ…ظ‡ظ…ط§ ظƒط§ظ† ط¯ظٹظ†ظ‡ظ…."
]
print("\nStarting Hate Speech Evaluation...\n")

for comment in test_comments:
    results = classifier(comment)

    print("=" * 60)
    print("Comment:", comment)

    for result in results[0]:
        print(f"{result['label']}: {result['score']:.4f}")
