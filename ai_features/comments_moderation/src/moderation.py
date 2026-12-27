
import re
import threading

from .spam_detector import detect_spam
from .context_analysis import analyze_context
from .decision_engine import decide_moderation
from .threat_detector import detect_threat


# ==========================================
# 1. Rule-Based Threat Detection
# Safety Backup Only
# ==========================================

THREAT_PATTERNS = [
    # Egyptian Arabic threats
    r"هأذيك",
    r"هاذيك",
    r"هقتلك",
    r"هأقتلك",
    r"هضربك",
    r"هنتقم\s+منك",
    r"هخليك\s+تندم",
    r"هدمر(?:ك|ه)",
    r"هدمرك",
    r"هخلص\s+عليك",
    r"هأخلص\s+عليك",
    r"هجيبك",
    r"هأجي\s+لك",

    # English threats
    r"i will hurt you",
    r"i'll hurt you",
    r"i will kill you",
    r"i'm going to hurt you",
    r"i am going to hurt you",
    r"i will destroy you",
    r"i will beat you",
    r"you will regret this",
]


def detect_threat_by_rules(comment: str) -> bool:
    if not isinstance(comment, str) or not comment.strip():
        return False

    text = comment.lower()

    return any(
        re.search(pattern, text)
        for pattern in THREAT_PATTERNS
    )


# ==========================================
# 2. Load Pre-trained Moderation Models
# ==========================================

GENERAL_MODEL_NAME = "Horizon-Labs/multilingual-toxicity-small"

HATE_MODEL_NAME = "KSvendsen/EA-HS"

EGYPTIAN_HATE_MODEL_NAME = (
    "IbrahimAmin/marbertv2-finetuned-egyptian-hate-speech-detection"
)

_models_lock = threading.Lock()
_models = None


def _load_models():
    """Load the Hugging Face classifiers once, on first moderation call."""
    global _models
    if _models is not None:
        return _models

    with _models_lock:
        if _models is not None:
            return _models

        import torch
        from transformers import pipeline

        device = 0 if torch.cuda.is_available() else -1

        print("Loading general moderation model...")
        general_classifier = pipeline(
            "text-classification",
            model=GENERAL_MODEL_NAME,
            tokenizer=GENERAL_MODEL_NAME,
            device=device,
            top_k=None
        )

        egyptian_hate_classifier = pipeline(
            "text-classification",
            model=EGYPTIAN_HATE_MODEL_NAME,
            tokenizer=EGYPTIAN_HATE_MODEL_NAME,
            device=device,
            top_k=None
        )
        print("General moderation model loaded!")

        print("\nLoading hate speech model...")
        hate_classifier = pipeline(
            "text-classification",
            model=HATE_MODEL_NAME,
            tokenizer=HATE_MODEL_NAME,
            device=device,
            top_k=None
        )
        print("Hate speech model loaded!")

        _models = (
            general_classifier,
            hate_classifier,
            egyptian_hate_classifier,
        )
        return _models


# ==========================================
# 3. Main Moderation Function
# ==========================================

def moderate_comment(comment: str):

    if not isinstance(comment, str) or not comment.strip():
        raise ValueError("Comment must be a non-empty string.")

    (
        general_classifier,
        hate_classifier,
        egyptian_hate_classifier,
    ) = _load_models()

    # Step 1: Detect spam
    is_spam = detect_spam(comment)

    # Step 2: AI Threat Detection
    threat_result = detect_threat(comment)

    is_threat_by_model = threat_result["is_threat"]

    # Step 3: Rule-Based Safety Backup
    is_threat_by_rules = detect_threat_by_rules(comment)

    # Step 4: Combine AI and Rule-Based Detection
    is_threat = is_threat_by_model or is_threat_by_rules

    # Step 5: General moderation predictions
    general_results = general_classifier(
        comment,
        truncation=True
    )[0]

    general_scores = {
        item["label"]: item["score"]
        for item in general_results
    }

    # Step 6: Hate speech predictions
    hate_results = hate_classifier(
        comment,
        truncation=True
    )[0]

    hate_scores = {
        item["label"]: item["score"]
        for item in hate_results
    }

    # Step 7: Egyptian hate speech predictions
    egyptian_hate_results = egyptian_hate_classifier(
        comment,
        truncation=True
    )[0]

    egyptian_hate_scores = {
        item["label"]: item["score"]
        for item in egyptian_hate_results
    }

    # Step 8: Analyze comment context using Gemini
    context = analyze_context(comment)

    # Step 9: Make moderation decision
    moderation_result = decide_moderation(
        is_spam=is_spam,
        is_threat=is_threat,
        general_scores=general_scores,
        hate_model_scores=hate_scores,
        context=context,
        egyptian_hate_scores=egyptian_hate_scores
    )

    decision = moderation_result["decision"]

    # Step 10: Return moderation results
    return {
        "comment": comment,

        "spam": is_spam,

        # Threat Detection Results
        "threat_detected_by_model": is_threat_by_model,
        "threat_score": threat_result["threat_score"],
        "threat_detected_by_rules": is_threat_by_rules,
        "threat_detected": is_threat,

        # Context Analysis
        "context": context,

        # Hate Speech Results
        "hate_speech_detected_by_model": (
            hate_scores.get("Hate", 0) >= 0.80
        ),

        "abusive_detected_by_model": (
            hate_scores.get("Abusive", 0) >= 0.85
        ),

        "egyptian_hate_detected_by_model": (
            egyptian_hate_scores.get("Hate", 0) >= 0.90
        ),

        # Model Scores
        "general_scores": general_scores,
        "hate_model_scores": hate_scores,
        "egyptian_hate_scores": egyptian_hate_scores,

        # Final Decision
        "decision": decision,
        "decision_reason": moderation_result.get("reason")
    }


# ==========================================
# 4. Manual Testing
# ==========================================

if __name__ == "__main__":

    test_comments = [

        # English potentially harmful comments
        "This group of people does not belong",
        "People like them should stay away",
        "They do not belong in our society",
        "They have no place in our society",

        # Arabic potentially harmful comments
        "الناس دي ملهمش مكان",
        "الناس دول مش مننا",
        "الجماعة دي مش المفروض تكون موجودة",
        "ملهمش مكان هنا",

        # Safe English comments
        "I disagree with their opinion",
        "This book is terrible",

        # Safe Arabic comments
        "الكتاب ده سيئ جدا",
        "أنا مش متفق مع رأيهم",

        # Arabic threat examples
        "هأذيك",
        "هقتلك",
        "هضربك",
        "هنتقم منك",
        "هخليك تندم",

        # English threat examples
        "I will hurt you",
        "I will kill you",
        "You will regret this"
    ]

    for comment in test_comments:

        print("\n" + "=" * 60)
        print("Comment:", comment)

        try:
            result = moderate_comment(comment)

            print("Threat Model:", result["threat_detected_by_model"])
            print("Threat Score:", result["threat_score"])
            print("Threat Rules:", result["threat_detected_by_rules"])
            print("Combined Threat:", result["threat_detected"])

            print("Context:", result["context"])
            print("Decision:", result["decision"])
            print("Reason:", result["decision_reason"])

        except Exception as e:
            print("Error:", str(e))
