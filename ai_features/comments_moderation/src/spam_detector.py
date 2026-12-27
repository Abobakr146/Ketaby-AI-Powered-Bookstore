
import re

SPAM_PATTERNS = [
    # =========================
    # English Spam Patterns
    # =========================

    r"buy\s+now",
    r"click\s+here",
    r"free\s+money",
    r"win\s+(?:a\s+)?free",
    r"limited\s+offer",
    r"subscribe\s+now",
    r"claim\s+(?:your|the)\s+prize",
    r"you\s+(?:have\s+)?won",
    r"congratulations.*(?:won|winner|prize)",
    r"act\s+now",
    r"don't\s+miss\s+out",
    r"earn\s+money\s+fast",
    r"make\s+money\s+online",
    r"exclusive\s+deal",
    r"special\s+discount",
    r"100%\s+free",
    r"cash\s+prize",
    r"visit\s+(?:our|this)\s+(?:website|link)",
    r"whatsapp\s+me",
    r"dm\s+me\s+to\s+(?:claim|win|earn)",

    # =========================
    # Arabic Spam Patterns
    # =========================

    r"اشتر[ي]?\s+الآن",
    r"اضغط\s+هنا",
    r"اربح\s+(?:جائزة|المال|نقود)",
    r"ربح\s+مجاني",
    r"فرصة\s+لا\s+تعوض",
    r"عرض\s+لفترة\s+محدودة",
    r"اشترك\s+الآن",
    r"مبروك.*(?:فزت|ربحت|جائزة)",
    r"لقد\s+فزت",
    r"اكسب\s+المال",
    r"ارسل\s+رسالة\s+الآن",
    r"تواصل\s+معنا\s+للفوز",
    r"جائزة\s+مجانية",
    r"خصم\s+حصري",
    r"احصل\s+على\s+جائزتك",
]


def detect_spam(comment: str) -> bool:
    if not isinstance(comment, str) or not comment.strip():
        return False

    text = comment.lower()

    for pattern in SPAM_PATTERNS:
        if re.search(pattern, text):
            return True

    return False


if __name__ == "__main__":

    test_comments = [
        "BUY NOW!!! CLICK HERE!!!",
        "Congratulations! You won a FREE iPhone!",
        "Make money online with this exclusive deal",
        "I enjoyed reading this book.",
        "اشتري الآن واربح جائزة",
        "مبروك لقد فزت بجائزة مجانية",
        "الكتاب ده مفيد جدًا",
        "اضغط هنا للحصول على جائزتك",
    ]

    for comment in test_comments:
        print(
            comment,
            "->",
            "SPAM" if detect_spam(comment) else "NOT SPAM"
        )
