
import re

HATE_SPEECH_PATTERNS = [
    # English patterns
    r"this group of people does not belong",
    r"people like them should stay away",
    r"they do not belong in our society",
    r"they have no place in our society",

    # Arabic patterns
    r"ط§ظ„ظ†ط§ط³ ط¯ظٹ ظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ†",
    r"ط§ظ„ظ†ط§ط³ ط¯ظˆظ„ ظ…ط´ ظ…ظ†ظ†ط§",
    r"ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظ…ط´ ط§ظ„ظ…ظپط±ظˆط¶ طھظƒظˆظ† ظ…ظˆط¬ظˆط¯ط©",
    r"ظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ† ظ‡ظ†ط§",
]


def detect_hate_speech_by_rules(comment: str) -> bool:
    text = comment.lower()

    return any(
        re.search(pattern, text)
        for pattern in HATE_SPEECH_PATTERNS
    )
if __name__ == "__main__":

    test_comments = [
        # English
        "This group of people does not belong",
        "People like them should stay away",
        "They do not belong in our society",
        "They have no place in our society",

        # Arabic
        "ط§ظ„ظ†ط§ط³ ط¯ظٹ ظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ†",
        "ط§ظ„ظ†ط§ط³ ط¯ظˆظ„ ظ…ط´ ظ…ظ†ظ†ط§",
        "ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظ…ط´ ط§ظ„ظ…ظپط±ظˆط¶ طھظƒظˆظ† ظ…ظˆط¬ظˆط¯ط©",
        "ظ…ظ„ظ‡ظ…ط´ ظ…ظƒط§ظ† ظ‡ظ†ط§",

        # Negative examples
        "I disagree with their opinion",
        "This book is terrible",
        "ط§ظ„ظƒطھط§ط¨ ط¯ظ‡ ط³ظٹط¦ ط¬ط¯ظ‹ط§",
        "ط£ظ†ط§ ظ…ط´ ظ…طھظپظ‚ ظ…ط¹ ط±ط£ظٹظ‡ظ…",
        # Context testing
        "The reviewer wrote: They have no place in our society",
        "I do not believe they have no place in our society",
        "That person is terrible",
        "This group has a terrible opinion"]

    for comment in test_comments:
        result = detect_hate_speech_by_rules(comment)

        print(f"\nComment: {comment}")
        print(f"Hate Speech Rule Match: {result}")
