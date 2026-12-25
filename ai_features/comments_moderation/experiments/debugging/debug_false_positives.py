
from src.moderation import moderate_comment

comment = "ط£ظ†ط§ ط¶ط¯ ظ‚ط±ط§ط±ط§طھ ط§ظ„ط¬ظ…ط§ط¹ط© ط¯ظٹ ظˆظ…ط´ ظ…ظ‚طھظ†ط¹ ط¨ط³ظٹط§ط³ط§طھظ‡ط§."

result = moderate_comment(comment)

print("\nComment:", result["comment"])
print("\nContext:", result["context"])

print("\nGeneral Model Scores:")
for label, score in result["general_scores"].items():
    print(f"{label}: {score:.4f}")

print("\nEA-HS Scores:")
for label, score in result["hate_model_scores"].items():
    print(f"{label}: {score:.4f}")

print("\nMARBERT Scores:")
for label, score in result["egyptian_hate_scores"].items():
    print(f"{label}: {score:.4f}")

print("\nDecision:", result["decision"])
print("Reason:", result["decision_reason"])

