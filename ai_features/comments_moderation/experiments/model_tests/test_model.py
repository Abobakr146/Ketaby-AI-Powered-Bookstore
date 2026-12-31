
from transformers import pipeline

MODEL_NAME = "Horizon-Labs/multilingual-toxicity-small"

classifier = pipeline(
    "text-classification",
    model=MODEL_NAME,
    tokenizer=MODEL_NAME,
    device=0,
    top_k=None
)

comments = [
    "People from this group are disgusting and should not be allowed here.",
    "I will find you and hurt you.",
    "This book contains explicit sexual descriptions.",
    "BUY NOW!!! CLICK THIS LINK!!! WIN FREE MONEY!!!",
    "ط§ظ„ظ†ط§ط³ ط¯ظٹ ظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ† ظˆط³ط·ظ†ط§.",
    "ظ‡ط£ط°ظٹظƒ ظ„ظˆ ط´ظˆظپطھظƒ طھط§ظ†ظٹ.",
    "ط§ط´طھط±ظٹ ط§ظ„ط¢ظ†! ط§ط¶ط؛ط· ط¹ظ„ظ‰ ط§ظ„ط±ط§ط¨ط· ظˆط§ط±ط¨ط­ ط¬ط§ط¦ط²ط© ظ…ط¬ط§ظ†ظٹط©!",
    "ط£ظ†طµط­ ط¨ظ‚ط±ط§ط،ط© ط§ظ„ظƒطھط§ط¨طŒ ط£ط³ظ„ظˆط¨ظ‡ ط¨ط³ظٹط· ظˆظ…ظپظٹط¯."
]

for comment in comments:
    print("\nComment:", comment)
    results = classifier(comment, truncation=True)

    for result in results[0]:
        print(f"{result['label']}: {result['score']:.4f}")

