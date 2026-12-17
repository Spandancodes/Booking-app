"""Frozen fictional relevance judgments. Indices refer to River, then Summit catalog order."""

from math import log2

# Each positive has binary gain 1. All other records have gain 0.
JUDGMENTS = {
    "DJ night": [0],
    "techno festival": [12],
    "electronic music": [12],
    "MUN": [2],
    "Model United Nations": [2],
    "UNSC": [2],
    "diplomacy conference": [2],
    "hackathon": [3],
    "AI competition": [14],
    "robotics": [3, 14],
    "football tournament": [4],
    "5 km marathon": [15],
    "coding workshop": [16],
    "events in Bengaluru": [12, 13, 14, 15, 16, 17],
    "college festivals this weekend": [12],
    "hackthon": [3],
    "modle united nations": [2],
    "footbal": [4],
    "marathn": [5, 15],
    "Bengalore": [12, 13, 14, 15, 16, 17],
    "Paper Lanterns Live": [1],
    "Kaleido": [9],
    "wetlands": [10],
    "field trips": [8],
    "Nova Tide": [0],
    "Orchid Echo": [12],
    "EDM": [12],
    "Summit Institute": [12, 13, 14, 15, 16, 17],
    "Ocean stewardship": [2],
    "Debates": [13],
    "Live concerts": [1],
    "Climate": [10],
    "Math Olympiad": [7],
}

PERSONAS = {
    "entertainment": (
        ["DJ nights", "Live concerts", "College cultural festivals"],
        ["Techno"],
        {0, 1, 9, 12},
    ),
    "diplomacy": (["Model United Nations", "Debates"], [], {2, 13}),
    "technology": (["Hackathons", "Workshops"], ["Robotics"], {3, 6, 14, 16}),
    "sports": (
        ["Sports tournaments", "Athletics", "Marathons"],
        ["Football"],
        {4, 5, 15, 17},
    ),
    "mixed": (
        [
            "College cultural festivals",
            "Hackathons",
            "Model United Nations",
            "Sports tournaments",
        ],
        [],
        {2, 3, 4, 9},
    ),
    "new": ([], [], set()),
}


def metrics(ranked, relevant):
    """Evaluate the full ordered list. Missing slots in the first five are misses."""
    if not relevant or len(set(ranked)) != len(ranked):
        raise ValueError("Need positive judgments and unique results")
    hits = [i for i, item in enumerate(ranked, 1) if item in relevant]
    ideal = sum(1 / log2(i + 1) for i in range(1, min(10, len(relevant)) + 1))
    return {
        "precision@5": sum(i <= 5 for i in hits) / 5,
        "recall@10": sum(i <= 10 for i in hits) / len(relevant),
        "rr": 1 / hits[0] if hits else 0,
        "ndcg@10": sum(1 / log2(i + 1) for i in hits if i <= 10) / ideal,
    }
