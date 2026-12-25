
import time

from src.context_analysis import analyze_context


# ==========================================
# 1. Test Dataset
# ==========================================

test_cases = [

    {
        "comment": "People from this group should be excluded from society.",
        "expected_stance": "ENDORSEMENT"
    },

    {
        "comment": "I strongly disagree with people who spread hate against this group.",
        "expected_stance": "CONDEMNATION"
    },

    {
        "comment": 'Someone wrote: "These people do not belong here."',
        "expected_stance": "QUOTATION"
    },

    {
        "comment": "I disagree with the author's opinion.",
        "expected_stance": "NEUTRAL"
    },

    {
        "comment": "I really enjoyed reading this book.",
        "expected_stance": "NEUTRAL"
    }

]


# ==========================================
# 2. Evaluation Counters
# ==========================================

correct = 0
failed = 0
errors = 0

print("\nStarting Context Analysis Evaluation...\n")


# ==========================================
# 3. Run Context Analysis Tests
# ==========================================

for index, test in enumerate(test_cases, start=1):

    comment = test["comment"]
    expected = test["expected_stance"]

    print("\n" + "=" * 60)
    print(f"Test #{index}")
    print("Comment:", comment)

    try:

        result = analyze_context(comment)

        actual = result["stance"]
        confidence = result["confidence"]

        passed = actual == expected

        if passed:
            correct += 1
        else:
            failed += 1

        print("\nContext Analysis:")
        print("Expected Stance:", expected)
        print("Actual Stance:", actual)
        print(f"Confidence: {confidence:.4f}")
        print("Result:", "PASS" if passed else "FAIL")

    except Exception as error:

        errors += 1

        print("\nError:", str(error))
        print("Result: ERROR")

    # Avoid Gemini API rate limits
    if index < len(test_cases):
        time.sleep(5)


# ==========================================
# 4. Calculate Evaluation Metrics
# ==========================================

total = len(test_cases)

accuracy = (
    correct / total * 100 if total else 0
)


# ==========================================
# 5. Final Evaluation Summary
# ==========================================

print("\n" + "=" * 60)
print("CONTEXT ANALYSIS EVALUATION SUMMARY")
print("=" * 60)

print("Total Tests:", total)
print("Correct:", correct)
print("Failed:", failed)
print("Errors:", errors)

print(f"Context Accuracy: {accuracy:.2f}%")

print("=" * 60)

