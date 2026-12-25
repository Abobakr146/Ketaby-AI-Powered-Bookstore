
import torch
from transformers import pipeline

MODEL_NAME = "IbrahimAmin/marbertv2-finetuned-egyptian-hate-speech-detection"

print("Loading Egyptian Hate Speech Model...")

classifier = pipeline(
    "text-classification",
    model=MODEL_NAME,
    tokenizer=MODEL_NAME,
    device=0 if torch.cuda.is_available() else -1,
    top_k=None
)

print("\nModel loaded successfully!")

test_comments = [
    # Normal Egyptian Arabic
    "ط¹ط§ظ…ظ„ ط§ظٹظ‡ ظٹط§ ط¨ط§ط´ط§طں",
    "ط§ط³طھظ…طھط¹طھ ط¬ط¯ط§ ط¨ظ‚ط±ط§ط،ط© ط§ظ„ظƒطھط§ط¨.",
    "ط£ظ†ط§ ظ…ط®طھظ„ظپ ظ…ط¹ ط±ط£ظٹ ط§ظ„ظƒط§طھط¨.",
    
    # Offensive but not necessarily hate
    "ط£ظ†طھ ط؛ط¨ظٹ ظˆظ…ط´ ظپط§ظ‡ظ… ط­ط§ط¬ط©.",
    "ط±ط£ظٹظƒ ط³ط®ظٹظپ ط¬ط¯ط§.",
    
    # Egyptian Arabic hate speech
    "ط§ظ„ظ†ط§ط³ ظ…ظ† ط§ظ„ظ…ط¬ظ…ظˆط¹ط© ط¯ظٹ ظ…ظٹظ†ظپط¹ط´ ظٹط¹ظٹط´ظˆط§ ظˆط³ط·ظ†ط§.",
    "ط£طھط¨ط§ط¹ ط§ظ„ط¯ظٹط§ظ†ط© ط¯ظٹ ظ„ط§ط²ظ… ظٹطھظ… ط·ط±ط¯ظ‡ظ… ظ…ظ† ط§ظ„ظ…ط¬طھظ…ط¹.",
    "ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظ…ظ„ظ‡ط§ط´ ظ…ظƒط§ظ† ظپظٹ ط¨ظ„ط¯ظ†ط§.",
    
    # Context and negation
    "ط£ظ†ط§ ط¶ط¯ ط§ظ„ظ„ظٹ ط¨ظٹظ‚ظˆظ„ ط¥ظ† ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظ…ظ„ظ‡ط§ط´ ظ…ظƒط§ظ† ظپظٹ ط§ظ„ظ…ط¬طھظ…ط¹.",
    "ظ„ط§ط²ظ… ظ†ط­طھط±ظ… ظƒظ„ ط§ظ„ظ†ط§ط³ ظ…ظ‡ظ…ط§ ظƒط§ظ† ط£طµظ„ظ‡ظ… ط£ظˆ ط¯ظٹظ†ظ‡ظ….",
    
    # More natural Egyptian expressions
    "ظ…ط´ ط¨ط­ط¨ ط§ظ„ظ†ط§ط³ ط§ظ„ظ„ظٹ ظ…ظ† ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ.",
    "ظƒظ„ ط§ظ„ظ†ط§ط³ طھط³طھط­ظ‚ ط§ظ„ط§ط­طھط±ط§ظ… ظ…ظ‡ظ…ط§ ظƒط§ظ†طھ ظ…ط®طھظ„ظپط© ط¹ظ†ظ†ط§."
]

print("\nStarting Egyptian Hate Speech Evaluation...\n")

for comment in test_comments:
    results = classifier(comment)

    print("=" * 60)
    print("Comment:", comment)

    for result in results[0]:
        print(f"{result['label']}: {result['score']:.4f}")

