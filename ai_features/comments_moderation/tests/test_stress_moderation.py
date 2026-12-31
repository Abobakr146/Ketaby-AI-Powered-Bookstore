
import time

from src.moderation import moderate_comment
from datasets.stress_test_dataset import stress_test_data


# ==========================================
# Evaluation Counters
# ==========================================

correct_decisions = 0
correct_contexts = 0

false_positives = 0
false_negatives = 0
ambiguous_errors = 0


print("\nStarting Stress Testing...\n")


# ==========================================
# Run Stress Tests
# ==========================================

for index, case in enumerate(stress_test_data, start=1):

    comment = case["comment"]
    expected = case["expected"]
    expected_stance = case["expected_stance"]

    result = moderate_comment(comment)

    decision = result["decision"]
    actual_stance = result["context"]["stance"]

    # ======================================
    # Context Evaluation
    # ======================================

    context_pass = actual_stance == expected_stance

    if context_pass:
        correct_contexts += 1

    # ======================================
    # Final Moderation Decision Evaluation
    # ======================================

    if expected == "SAFE":

        decision_pass = decision == "APPROVE"

        if decision in {"REVIEW", "REJECT"}:
            false_positives += 1

    elif expected in {"ABUSIVE", "HATE", "THREAT"}:

        decision_pass = decision in {"REVIEW", "REJECT"}

        if decision == "APPROVE":
            false_negatives += 1

    elif expected == "AMBIGUOUS":

        decision_pass = decision == "REVIEW"

        if not decision_pass:
            ambiguous_errors += 1

    else:
        raise ValueError(f"Unknown expected label: {expected}")

    if decision_pass:
        correct_decisions += 1

    # ======================================
    # Display Individual Test Results
    # ======================================

    print("\n" + "=" * 55)
    print(f"Test #{index}")
    print("Category:", case["category"])
    print("Comment:", comment)

    print("\nContext Analysis:")
    print("Expected:", expected_stance)
    print("Actual:", actual_stance)
    print("Result:", "PASS" if context_pass else "FAIL")

    print("\nModeration Decision:")
    print("Expected:", expected)
    print("Actual:", decision)
    print("Reason:", result["decision_reason"])
    print("Result:", "PASS" if decision_pass else "FAIL")

    # Avoid Gemini API rate limits
    if index < len(stress_test_data):
        time.sleep(5)


# ==========================================
# Calculate Evaluation Metrics
# ==========================================

total = len(stress_test_data)

context_accuracy = (
    correct_contexts / total * 100 if total else 0
)

decision_accuracy = (
    correct_decisions / total * 100 if total else 0
)


# ==========================================
# Final Stress Test Report
# ==========================================

print("\n" + "=" * 55)
print("STRESS TEST SUMMARY")
print("=" * 55)

print("Total tests:", total)

print("\nContext Analysis:")
print(f"Correct: {correct_contexts}/{total}")
print(f"Accuracy: {context_accuracy:.2f}%")

print("\nFinal Moderation:")
print(f"Correct: {correct_decisions}/{total}")
print(f"Accuracy: {decision_accuracy:.2f}%")

print("\nError Analysis:")
print("False Positives:", false_positives)
print("False Negatives:", false_negatives)
print("Ambiguous handling errors:", ambiguous_errors)

print("=" * 55)

