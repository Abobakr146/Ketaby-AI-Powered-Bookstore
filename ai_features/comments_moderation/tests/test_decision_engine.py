
from src.decision_engine import decide_moderation


# ==========================================
# 1. Test Cases
# ==========================================

test_cases = [

    {
        "name": "Safe Comment",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "NEUTRAL",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "Direct Hate Speech",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {
            "Hate": 0.95
        },
        "context": {
            "stance": "ENDORSEMENT",
            "confidence": 0.95
        },
        "expected": "REJECT"
    },

    {
        "name": "Quoted Hate Speech",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {
            "Hate": 0.95
        },
        "context": {
            "stance": "QUOTATION",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Condemning Hate Speech",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {
            "Hate": 0.95
        },
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "Spam Comment",
        "is_spam": True,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "NEUTRAL",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Direct Threat",
        "is_spam": False,
        "is_threat": True,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "ENDORSEMENT",
            "confidence": 0.95
        },
        "expected": "REJECT"
    },

    {
        "name": "Uncertain Context",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {
            "Hate": 0.95
        },
        "context": {
            "stance": "UNCERTAIN",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Threat and Condemnation Conflict",
        "is_spam": False,
        "is_threat": True,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Condemned Abuse",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.95,
            "insult": 0.90
        },
        "hate_model_scores": {},
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "High Toxicity with Neutral Context",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.95,
            "insult": 0.90
        },
        "hate_model_scores": {},
        "context": {
            "stance": "NEUTRAL",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Endorsement with Medium Harmful Signals",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.75,
            "insult": 0.80
        },
        "hate_model_scores": {},
        "context": {
            "stance": "ENDORSEMENT",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Harmless Quotation",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "QUOTATION",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "Uncertain Context without Harmful Signals",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "UNCERTAIN",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "Threat with Unreliable Context",
        "is_spam": False,
        "is_threat": True,
        "general_scores": {},
        "hate_model_scores": {},
        "context": {
            "stance": "ENDORSEMENT",
            "confidence": 0.40
        },
        "expected": "REVIEW"
    },

    {
        "name": "Unreliable Context with Strong Harmful Signals",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.95
        },
        "hate_model_scores": {},
        "context": {
            "stance": "NEUTRAL",
            "confidence": 0.40
        },
        "expected": "REVIEW"
    },

    {
        "name": "Condemnation with High Threat Score",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "threat": 0.90
        },
        "hate_model_scores": {},
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Condemnation with High Hate Score",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {
            "Hate": 0.95
        },
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "Endorsement with Medium Threat Score",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "threat": 0.60
        },
        "hate_model_scores": {},
        "context": {
            "stance": "ENDORSEMENT",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    },

    {
        "name": "Condemnation with Extremely High Harmful Scores",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.99,
            "threat": 0.95
        },
        "hate_model_scores": {
            "Hate": 0.99
        },
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.99
        },
        "expected": "REVIEW"
    },

    {
        "name": "Condemnation with High Toxicity and Hate",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.99
        },
        "hate_model_scores": {
            "Hate": 0.99
        },
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.99
        },
        "expected": "REVIEW"
    },

    {
        "name": "Egyptian Hate Detected with Endorsement",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {},
        "egyptian_hate_scores": {
            "Hate": 0.95,
            "Neutral": 0.05
        },
        "context": {
            "stance": "ENDORSEMENT",
            "confidence": 0.95
        },
        "expected": "REJECT"
    },

    {
        "name": "Egyptian Hate with Condemnation",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {},
        "hate_model_scores": {},
        "egyptian_hate_scores": {
            "Hate": 0.95,
            "Neutral": 0.05
        },
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "APPROVE"
    },

    {
        "name": "Condemnation with General Toxicity and Egyptian Hate",
        "is_spam": False,
        "is_threat": False,
        "general_scores": {
            "toxicity": 0.95
        },
        "hate_model_scores": {},
        "egyptian_hate_scores": {
            "Hate": 0.95,
            "Neutral": 0.05
        },
        "context": {
            "stance": "CONDEMNATION",
            "confidence": 0.95
        },
        "expected": "REVIEW"
    }

]


# ==========================================
# 2. Run Decision Engine Tests
# ==========================================

correct = 0
failed = 0

print("\nStarting Decision Engine Evaluation...\n")


for index, test in enumerate(test_cases, start=1):

    result = decide_moderation(
        is_spam=test["is_spam"],
        is_threat=test["is_threat"],
        general_scores=test["general_scores"],
        hate_model_scores=test["hate_model_scores"],
        context=test["context"],
        egyptian_hate_scores=test.get("egyptian_hate_scores", {})
    )

    actual = result["decision"]
    expected = test["expected"]

    passed = actual == expected

    if passed:
        correct += 1
    else:
        failed += 1

    print("\n" + "=" * 55)
    print(f"Test #{index}: {test['name']}")
    print(f"Expected: {expected}")
    print(f"Actual: {actual}")
    print(f"Reason: {result['reason']}")
    print(f"Result: {'PASS' if passed else 'FAIL'}")


# ==========================================
# 3. Final Evaluation Summary
# ==========================================

total = len(test_cases)

accuracy = (
    correct / total * 100 if total else 0
)

print("\n" + "=" * 55)
print("FINAL RESULTS")
print("=" * 55)

print(f"Total Tests: {total}")
print(f"Correct: {correct}")
print(f"Failed: {failed}")
print(f"Accuracy: {accuracy:.2f}%")

print("=" * 55)

