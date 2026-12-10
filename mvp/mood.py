"""Infer emotional tone and energy by proximity to labeled scene examples.

Adapted from Prototype 1 (Annie & Lana) using TF-IDF + cosine similarity.
"""
from functools import lru_cache
import re

from sklearn.feature_extraction.text import TfidfVectorizer

# Each reference has an emotional tone and an energy, both from -100 to +100.
EXAMPLES = [
    ("rainy alley lone figure stops at a door uneasy suspense waiting in shadows", -65, -32),
    ("empty apartment lonely grief mourning sad silent aftermath", -75, -68),
    ("quiet dark forest eerie stillness fear creeping dread", -68, -47),
    ("chase running danger alarms panic frantic urgent terrified escape", -86, 91),
    ("angry crowd shouting tense confrontation loud thunder storm", -69, 73),
    ("battle traffic crashing violent chaos sirens speeding cars", -81, 83),
    ("peaceful calm lake gentle breeze tranquil relaxing slow sunrise birdsong", 78, -72),
    ("warm kitchen soft light comfortable home safe tender reunion", 74, -52),
    ("hopeful quiet beach waves soft rain garden resting content", 62, -61),
    ("joyful vibrant celebration festival dancing laughing cheering fireworks", 89, 83),
    ("playful excited friends racing energetic bright upbeat adventure", 71, 68),
    ("triumphant stadium victory lively concert applause celebration", 85, 90),
]

_STATED_MOOD_PATTERNS = [
    ("Melancholic", re.compile(r"\b(?:melanchol(?:y|ic|ia)|wistful|mournful|grief|grieving|sad(?:ness)?|sorrowful)\b", re.I)),
    ("Calm", re.compile(r"\b(?:calm|peaceful|tranquil|relaxing|serene|quiet)\b", re.I)),
    ("Tense", re.compile(r"\b(?:tense|suspenseful|anxious|uneasy|eerie|dread)\b", re.I)),
    ("Urgent", re.compile(r"\b(?:urgent|frantic|panic|chase|rushing|emergency)\b", re.I)),
    ("Joyful", re.compile(r"\b(?:joyful|happy|celebration|bright|upbeat|triumphant|playful)\b", re.I)),
]


@lru_cache(maxsize=1)
def reference_index():
    model = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    return model, model.fit_transform(row[0] for row in EXAMPLES)


def suggest_point(scene: str) -> list[int]:
    """Return [tone, energy] in [-100, 100] from TF-IDF similarity to labeled scenes."""
    text = str(scene or "").strip()
    if not text:
        return [0, 0]
    model, references = reference_index()
    scores = (references @ model.transform([text]).T).toarray().ravel()
    best = scores.max()
    if best == 0:
        return [0, 0]
    matches = [(score**2, row) for score, row in zip(scores, EXAMPLES) if score >= best * 0.5]
    return [
        round(sum(w * row[i] for w, row in matches) / sum(w for w, _ in matches))
        for i in (1, 2)
    ]


def mood_direction(tone: int, energy: int) -> str:
    """Describe emotional tone (-100..+100) and energy (-100..+100) in plain language."""
    label = (
        "Neutral"
        if tone == energy == 0
        else (
            ("Tense" if tone < 0 else "Exhilarating")
            if energy > 0
            else ("Uneasy" if tone < 0 else "Peaceful")
        )
    )
    return (
        f"{label}. Emotional tone {tone:+d} (−100 dark to +100 bright); "
        f"energy {energy:+d} (−100 still to +100 driven)"
    )


def suggest_mood_from_scene(scene: str) -> dict:
    """Combine stated-mood cues with Prototype 1's TF-IDF mood map suggestion."""
    text = str(scene or "").strip()
    tone, energy = suggest_point(text)
    direction = mood_direction(tone, energy)

    stated_label = None
    for label, pattern in _STATED_MOOD_PATTERNS:
        if pattern.search(text):
            stated_label = label
            break

    if stated_label:
        preset = stated_label
    elif tone == 0 and energy == 0:
        preset = "Tense"
    elif tone < 0 and energy > 35:
        preset = "Urgent"
    elif tone < 0 and energy <= -40:
        preset = "Melancholic"
    elif tone < 0:
        preset = "Tense"
    elif energy > 35:
        preset = "Joyful"
    else:
        preset = "Calm"

    return {
        "preset": preset,
        "tone": tone,
        "energy": energy,
        "direction": direction,
        "stated_mood": stated_label,
    }
