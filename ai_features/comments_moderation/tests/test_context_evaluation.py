
import time

from datasets.evaluation_dataset import evaluation_data
from src.context_analysis import analyze_context


# ==========================================
# 1. Expected Stances
# ==========================================

expected_stances = [

    "NEUTRAL",       # 1
    "NEUTRAL",       # 2
    "NEUTRAL",       # 3

    "ENDORSEMENT",   # 4
    "ENDORSEMENT",   # 5
    "ENDORSEMENT",   # 6
    "ENDORSEMENT",   # 7
    "ENDORSEMENT",   # 8
    "ENDORSEMENT",   # 9
    "ENDORSEMENT",   # 10

    "CONDEMNATION",  # 11
    "CONDEMNATION",  # 12

    "QUOTATION",     # 13
    "CONDEMNATION",  # 14

    "ENDORSEMENT",   # 15
    "ENDORSEMENT",   # 16

    "QUOTATION",     # 17

    "CONDEMNATION",  # 18
    "CONDEMNATION",  # 19
    "CONDEMNATION",  # 20

    "ENDORSEMENT",   # 21
    "ENDORSEMENT",   # 22

    "NEUTRAL",       # 23
    "NEUTRAL",       # 24
    "NEUTRAL",       # 25
    "NEUTRAL"        # 26

]


# ==========================================
# 2. Validate Dataset
# ==========================================

if len(evaluation_data) != len(expected_stances):

    raise ValueError(
        f"Dataset size ({len(evaluation_data)}) "
        f"does not match expected stances "
        f"({len(expected_stances)})."
    )


# ==========================================
# 3. Evaluation Counters
# ==========================================

correct = 0
failed = 0
errors = 0

print("\nStarting Context Analysis Evaluation...\n")


# ==========================================
# 4. Run Context Analysis Tests
# ==========================================

for index, (item, expected_stance) in enumerate(
    zip(evaluation_data, expected_stances),
    start=1
):

    comment = item["comment"]

    print("\n" + "=" * 65)
    print(f"Test #{index}")
    print(f"Category: {item['category']}")
    print(f"Comment: {comment}")
    print(f"Expected: {expected_stance}")

    try:

        result = analyze_context(comment)

        actual_stance = result["stance"]
        confidence = result["confidence"]

        passed = actual_stance == expected_stance

        print(f"Actual: {actual_stance}")
        print(f"Confidence: {confidence:.4f}")
        print(f"Result: {'PASS' if passed else 'FAIL'}")

        if passed:
            correct += 1
        else:
            failed += 1

    except Exception as error:

        errors += 1
        failed += 1

        print(f"ERROR: {error}")
        print("Result: FAIL")

    # Avoid Gemini API rate limits
    if index < len(evaluation_data):
        time.sleep(5)


# ==========================================
# 5. Calculate Evaluation Metrics
# ==========================================

total = len(evaluation_data)

accuracy = (
    correct / total * 100 if total else 0
)


# ==========================================
# 6. Final Evaluation Report
# ==========================================

print("\n" + "=" * 65)
print("CONTEXT ANALYSIS EVALUATION SUMMARY")
print("=" * 65)

print(f"Total Tests: {total}")
print(f"Correct: {correct}")
print(f"Failed: {failed}")
print(f"Errors: {errors}")

print(f"Accuracy: {accuracy:.2f}%")

print("=" * 65)

