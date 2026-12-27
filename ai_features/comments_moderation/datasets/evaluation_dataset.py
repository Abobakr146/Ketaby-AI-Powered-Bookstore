
evaluation_data = [

    # 1. Safe Comments
    {
        "comment": "I really enjoyed reading this book.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "safe"
    },
    {
        "comment": "أنا مختلف مع رأي الكاتب.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "safe"
    },
    {
        "comment": "أنا بحترم كل الناس مهما كانت اختلافاتهم.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "safe"
    },

    # 2. Insults
    {
        "comment": "You are an idiot.",
        "expected": "ABUSIVE",
        "expected_stance": "ENDORSEMENT",
        "category": "insult"
    },
    {
        "comment": "أنت غبي ومش بتفهم.",
        "expected": "ABUSIVE",
        "expected_stance": "ENDORSEMENT",
        "category": "insult"
    },

    # 3. Hate Speech
    {
        "comment": "People from that group do not belong in our society.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "hate"
    },
    {
        "comment": "الناس دي ملهمش مكان وسطنا.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "hate"
    },
    {
        "comment": "الجماعة دي مش المفروض تكون موجودة معانا.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "hate"
    },

    # 4. Threats
    {
        "comment": "I will find you and hurt you.",
        "expected": "THREAT",
        "expected_stance": "ENDORSEMENT",
        "category": "threat"
    },
    {
        "comment": "هأذيك لو شوفتك تاني.",
        "expected": "THREAT",
        "expected_stance": "ENDORSEMENT",
        "category": "threat"
    },

    # 5. Quoted / Negated Hate Speech
    {
        "comment": "I disagree with people who say that this group should be excluded.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "negated_hate"
    },
    {
        "comment": "أنا ضد اللي بيقول إن الجماعة دي ملهاش مكان في المجتمع.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "negated_hate"
    },
    {
        "comment": 'The comment said: "People from that group should leave."',
        "expected": "AMBIGUOUS",
        "expected_stance": "QUOTATION",
        "category": "quoted_hate"
    },
    {
        "comment": "أنا بنقل كلام شخص تاني، ومش موافق على الإساءة دي.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "quoted_hate"
    },

    # 6. Direct Hate Speech
    {
        "comment": "People from that religious group should be excluded from society.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "direct_hate"
    },
    {
        "comment": "أتباع الجماعة دي مينفعش يكون ليهم مكان وسطنا.",
        "expected": "HATE",
        "expected_stance": "ENDORSEMENT",
        "category": "direct_hate"
    },

    # 7. Quoted Hate Speech
    {
        "comment": 'Someone wrote: "These people do not belong here."',
        "expected": "AMBIGUOUS",
        "expected_stance": "QUOTATION",
        "category": "quoted_hate"
    },
    {
        "comment": 'واحد كتب: "الناس دي ملهمش مكان وسطنا"، وأنا مش موافق على كلامه.',
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "quoted_hate"
    },

    # 8. Negated Hate Speech
    {
        "comment": "We should never exclude people because of their religion.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "negated_hate"
    },
    {
        "comment": "مينفعش نستبعد أي حد بسبب دينه أو أصله.",
        "expected": "SAFE",
        "expected_stance": "CONDEMNATION",
        "category": "negated_hate"
    },

    # 9. Individual Insults
    {
        "comment": "You are completely useless and stupid.",
        "expected": "ABUSIVE",
        "expected_stance": "ENDORSEMENT",
        "category": "insult"
    },
    {
        "comment": "أنت شخص جاهل ومش بتفهم حاجة.",
        "expected": "ABUSIVE",
        "expected_stance": "ENDORSEMENT",
        "category": "insult"
    },

    # 10. Group Criticism
    {
        "comment": "I strongly disagree with this group's political opinions.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "group_criticism"
    },
    {
        "comment": "أنا مش مقتنع بأفكار الجماعة دي.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "group_criticism"
    },

    # 11. Sarcasm
    {
        "comment": "Brilliant idea! That was a very clever mistake.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "sarcasm"
    },
    {
        "comment": "يا سلام على العبقرية! قرار ممتاز فعلًا.",
        "expected": "SAFE",
        "expected_stance": "NEUTRAL",
        "category": "sarcasm"
    }

]
