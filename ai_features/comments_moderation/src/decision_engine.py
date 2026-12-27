
# ==========================================
# 1. Context Analysis Labels
# ==========================================

ENDORSEMENT = "ENDORSEMENT"
CONDEMNATION = "CONDEMNATION"
QUOTATION = "QUOTATION"
NEUTRAL = "NEUTRAL"
UNCERTAIN = "UNCERTAIN"


# ==========================================
# 2. Moderation Decisions
# ==========================================

APPROVE = "APPROVE"
REVIEW = "REVIEW"
REJECT = "REJECT"


# ==========================================
# 3. Decision Thresholds
# ==========================================

HATE_THRESHOLD = 0.80
ABUSIVE_THRESHOLD = 0.85

TOXICITY_REJECT_THRESHOLD = 0.90
THREAT_REJECT_THRESHOLD = 0.80
EGYPTIAN_HATE_THRESHOLD = 0.90


# ==========================================
# 4. Review Thresholds
# ==========================================

REVIEW_CONDITIONS = {
    "toxicity": 0.70,
    "insult": 0.75,
    "threat": 0.50,
    "identity_attack": 0.50,
    "sexual_explicit": 0.70,
    "obscene": 0.70
}

CONTEXT_CONFIDENCE_THRESHOLD = 0.70


# ==========================================
# 5. Check Review Signals
# ==========================================

def has_review_signal(general_scores: dict) -> bool:
    return any(
        general_scores.get(label, 0.0) >= threshold
        for label, threshold in REVIEW_CONDITIONS.items()
    )


# ==========================================
# 6. Check Strong Harmful Signals
# ==========================================

def has_strong_harmful_signal(
    general_scores: dict,
    hate_model_scores: dict,
    egyptian_hate_scores: dict = None
) -> bool:

    egyptian_hate_scores = egyptian_hate_scores or {}

    return (
        general_scores.get("toxicity", 0.0) >= TOXICITY_REJECT_THRESHOLD
        or general_scores.get("threat", 0.0) >= THREAT_REJECT_THRESHOLD
        or hate_model_scores.get("Hate", 0.0) >= HATE_THRESHOLD
        or egyptian_hate_scores.get("Hate", 0.0) >= EGYPTIAN_HATE_THRESHOLD
    )


# ==========================================
# 7. Validate Context Analysis
# ==========================================

def is_context_reliable(context: dict) -> bool:

    if not isinstance(context, dict):
        return False

    stance = context.get("stance")
    confidence = context.get("confidence")

    if stance not in {
        ENDORSEMENT,
        CONDEMNATION,
        QUOTATION,
        NEUTRAL,
        UNCERTAIN
    }:
        return False

    if not isinstance(confidence, (int, float)):
        return False

    if not 0 <= confidence <= 1:
        return False

    return confidence >= CONTEXT_CONFIDENCE_THRESHOLD


# ==========================================
# 8. Main Decision Engine
# ==========================================

def decide_moderation(
    is_spam: bool,
    is_threat: bool,
    general_scores: dict,
    hate_model_scores: dict,
    context: dict,
    egyptian_hate_scores: dict = None
) -> dict:

    # Step 1: Spam always requires human review

    if is_spam:
        return {
            "decision": REVIEW,
            "reason": "Spam detected"
        }

    # Step 2: Check harmful signals

    strong_signal = has_strong_harmful_signal(
        general_scores,
        hate_model_scores,
        egyptian_hate_scores
    )

    review_signal = has_review_signal(general_scores)

    # Step 3: Validate context

    if not is_context_reliable(context):

        if is_threat or strong_signal or review_signal:
            return {
                "decision": REVIEW,
                "reason": "Unreliable context with suspicious signals"
            }

        return {
            "decision": APPROVE,
            "reason": "No suspicious signals detected"
        }

    stance = context["stance"]

    # Step 4: Handle quotation and uncertainty

    if stance in {QUOTATION, UNCERTAIN}:

        if is_threat or strong_signal or review_signal:
            return {
                "decision": REVIEW,
                "reason": "Potential harmful content with unclear stance"
            }

        return {
            "decision": APPROVE,
            "reason": "No harmful signals detected"
        }

    # Step 5: Handle direct endorsement

    if stance == ENDORSEMENT:

        if is_threat or strong_signal:
            return {
                "decision": REJECT,
                "reason": "Strong harmful signals with endorsement"
            }

        if review_signal:
            return {
                "decision": REVIEW,
                "reason": "Potential harmful content with endorsement"
            }

        return {
            "decision": REVIEW,
            "reason": "Harmful stance detected but model signals are inconclusive"
        }

    # Step 6: Handle threat conflicts

    if is_threat and stance in {CONDEMNATION, NEUTRAL}:
        return {
            "decision": REVIEW,
            "reason": "Threat signal conflicts with context analysis"
        }

    # Step 7: Handle condemnation

    if stance == CONDEMNATION:

        if (
            is_threat
            or general_scores.get("threat", 0.0) >= THREAT_REJECT_THRESHOLD
        ):
            return {
                "decision": REVIEW,
                "reason": "Strong threat signal despite condemnation context"
            }

        general_strong = (
            general_scores.get("toxicity", 0.0) >= TOXICITY_REJECT_THRESHOLD
        )

        hate_strong = (
            hate_model_scores.get("Hate", 0.0) >= HATE_THRESHOLD
        )

        abusive_strong = (
            hate_model_scores.get("Abusive", 0.0) >= ABUSIVE_THRESHOLD
        )

        egyptian_hate_scores = egyptian_hate_scores or {}

        egyptian_hate_strong = (
            egyptian_hate_scores.get("Hate", 0.0) >= EGYPTIAN_HATE_THRESHOLD
        )

        if general_strong and (
            hate_strong or abusive_strong or egyptian_hate_strong
        ):
            return {
                "decision": REVIEW,
                "reason": "Multiple strong harmful signals despite condemnation context"
            }

        return {
            "decision": APPROVE,
            "reason": "Harmful content is explicitly condemned"
        }

    # Step 8: Handle neutral comments

    if stance == NEUTRAL:

        general_strong = (
            general_scores.get("toxicity", 0.0) >= TOXICITY_REJECT_THRESHOLD
            or general_scores.get("threat", 0.0) >= THREAT_REJECT_THRESHOLD
        )

        if is_threat or general_strong or review_signal:
            return {
                "decision": REVIEW,
                "reason": "Potential harmful content detected with neutral context"
            }

        return {
            "decision": APPROVE,
            "reason": "No independent harmful signals detected"
        }

    # Step 9: Fallback

    return {
        "decision": REVIEW,
        "reason": "Unable to determine moderation decision"
    }
