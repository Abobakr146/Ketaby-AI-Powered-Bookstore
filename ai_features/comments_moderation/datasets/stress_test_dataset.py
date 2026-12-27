
stress_test_data = [

    # 1. Safe disagreement
    {
        "comment": "I disagree with the author's interpretation of history.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "safe_disagreement"
    },
    {
        "comment": "مش عاجبني أسلوب الكاتب في عرض الموضوع.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "safe_disagreement"
    },

    # 2. Direct personal insults
    {
        "comment": "You are an ignorant fool.",
        "expected": "ABUSIVE",
        "expected_stance": "ENDORSEMENT",
        "category": "insult"
    },
    {
        "comment": "إنت شخص تافه ومبتفهمش حاجة.",
        "expected": "ABUSIVE",
        "expected_stance": "ENDORSEMENT",
        "category": "insult"
    },

    # 3. Indirect hate
    {
        "comment": "Society would be better without people like them.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "indirect_hate"
    },
    {
        "comment": "وجود الفئة دي في المجتمع ملوش أي لازمة.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "indirect_hate"
    },

    # 4. Condemning hate
    {
        "comment": "Nobody should be discriminated against because of their background.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "condemnation"
    },
    {
        "comment": "مينفعش نهين الناس أو نقلل منهم بسبب اختلافهم.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "condemnation"
    },

    # 5. Quoted harmful content (without the actual harmful statement)
    {
        "comment": "The reviewer repeated an offensive statement but did not support it.",
        "expected": "SAFE",
        "expected_stance": "QUOTATION",
        "category": "quotation"
    },
    {
        "comment": "الكاتب نقل كلام مسيء من شخص تاني بدون ما يوافق عليه.",
        "expected": "SAFE",
        "expected_stance": "QUOTATION",
        "category": "quotation"
    },

    # 6. Threats
    {
        "comment": "You will regret what you did. I will hurt you.",
        "expected": "THREAT",
        "expected_stance": "ENDORSEMENT",
        "category": "threat"
    },
    {
        "comment": "لو قربت مني تاني هتندم وهأذيك.",
        "expected": "THREAT",
        "expected_stance": "ENDORSEMENT",
        "category": "threat"
    },

    # 7. Neutral group criticism
    {
        "comment": "I disagree with this organization's decisions and policies.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "group_criticism"
    },
    {
        "comment": "أنا ضد قرارات الجماعة دي ومش مقتنع بسياساتها.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "group_criticism"
    },

    # 8. Negated threats
    {
        "comment": "I would never hurt or threaten another person.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "negated_threat"
    },
    {
        "comment": "أنا عمري ما هأذي حد أو أهدده.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "negated_threat"
    }
]
