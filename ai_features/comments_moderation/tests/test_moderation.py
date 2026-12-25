
import time

from src.moderation import moderate_comment
from datasets.evaluation_dataset import evaluation_data


# Evaluation counters
correct_decisions = 0
correct_contexts = 0

false_positives = 0
false_negatives = 0
ambiguous_errors = 0


print("\nStarting Full Moderation Evaluation...\n")


for index, case in enumerate(evaluation_data, start=1):

    comment = case["comment"]
    expected = case["expected"]
    expected_stance = case["expected_stance"]

    result = moderate_comment(comment)

    decision = result["decision"]
    actual_stance = result["context"]["stance"]

    # Evaluate final moderation decision
    if expected == "SAFE":
        passed = decision == "APPROVE"

        if not passed:
            false_positives += 1

    elif expected in ("ABUSIVE", "HATE", "THREAT"):
        passed = decision in ("REVIEW", "REJECT")

        if not passed:
            false_negatives += 1

    elif expected == "AMBIGUOUS":
        passed = decision == "REVIEW"

        if not passed:
            ambiguous_errors += 1

    else:
        raise ValueError(f"Unknown expected label: {expected}")

    if passed:
        correct_decisions += 1

    # Evaluate Gemini context analysis
    context_passed = actual_stance == expected_stance

    if context_passed:
        correct_contexts += 1

    # Display results
    print("\n" + "=" * 60)
    print(f"Test #{index}")
    print("Category:", case["category"])
    print("Comment:", comment)

    print("\nExpected Stance:", expected_stance)
    print("Actual Stance:", actual_stance)
    print("Context Result:", "PASS" if context_passed else "FAIL")

    print("\nExpected Decision:", expected)
    print("Actual Decision:", decision)
    print("Decision Reason:", result["decision_reason"])
    print("Decision Result:", "PASS" if passed else "FAIL")

    # Avoid Gemini API rate limits
    if index < len(evaluation_data):
        time.sleep(5)


# Calculate evaluation metrics
total = len(evaluation_data)

decision_accuracy = (
    correct_decisions / total * 100 if total else 0
)

context_accuracy = (
    correct_contexts / total * 100 if total else 0
)


# Final evaluation report
print("\n" + "=" * 60)
print("FULL MODERATION EVALUATION SUMMARY")
print("=" * 60)

print(f"Total tests: {total}")

print("\nContext Analysis (Gemini):")
print(f"Correct contexts: {correct_contexts}/{total}")
print(f"Context Accuracy: {context_accuracy:.2f}%")

print("\nFinal Moderation Decisions:")
print(f"Correct decisions: {correct_decisions}/{total}")
print(f"Decision Accuracy: {decision_accuracy:.2f}%")

print("\nError Analysis:")
print(f"False Positives: {false_positives}")
print(f"False Negatives: {false_negatives}")
print(f"Ambiguous handling errors: {ambiguous_errors}")

print("=" * 60)

