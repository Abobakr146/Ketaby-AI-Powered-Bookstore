
from src.moderation import moderate_comment


def print_section(title):
    print("\n" + "=" * 55)
    print(title)
    print("=" * 55)


def main():

    print_section("Ketaby Comments Moderation System")

    print("Live Moderation Demo")
    print("Type 'exit' to quit.")

    while True:

        comment = input("\nEnter a comment: ")

        if comment.strip().lower() == "exit":
            print("\nExiting moderation system...")
            break

        try:

            result = moderate_comment(comment)

            # ==========================================
            # 1. Comment
            # ==========================================

            print_section("INPUT COMMENT")
            print(result["comment"])

            # ==========================================
            # 2. Spam Detection
            # ==========================================

            print_section("SPAM DETECTION")
            print("Spam:", result["spam"])

            # ==========================================
            # 3. Threat Detection
            # ==========================================

            print_section("THREAT DETECTION")

            print(
                "AI Threat Model:",
                result["threat_detected_by_model"]
            )

            print(
                "Threat Score:",
                round(result["threat_score"], 4)
            )

            print(
                "Rule-Based Backup:",
                result["threat_detected_by_rules"]
            )

            print(
                "Combined Threat Result:",
                result["threat_detected"]
            )

            # ==========================================
            # 4. General Toxicity Model
            # ==========================================

            print_section("GENERAL TOXICITY MODEL")

            for label, score in result["general_scores"].items():
                print(f"{label}: {score:.4f}")

            # ==========================================
            # 5. EA-HS Hate Speech Model
            # ==========================================

            print_section("EA-HS HATE SPEECH MODEL")

            for label, score in result["hate_model_scores"].items():
                print(f"{label}: {score:.4f}")

            # ==========================================
            # 6. Egyptian Hate Speech Model
            # ==========================================

            print_section("EGYPTIAN HATE SPEECH MODEL")

            for label, score in result["egyptian_hate_scores"].items():
                print(f"{label}: {score:.4f}")

            # ==========================================
            # 7. Gemini Context Analysis
            # ==========================================

            print_section("GEMINI CONTEXT ANALYSIS")

            print("Stance:", result["context"]["stance"])

            print(
                "Confidence:",
                result["context"]["confidence"]
            )

            # ==========================================
            # 8. Final Moderation Decision
            # ==========================================

            print_section("FINAL MODERATION DECISION")

            print("Decision:", result["decision"])
            print("Reason:", result["decision_reason"])

            print("\n" + "=" * 55)

        except ValueError as error:
            print("\nInvalid input:", error)

        except Exception as error:
            print("\nModeration error:", error)


if __name__ == "__main__":
    main()
