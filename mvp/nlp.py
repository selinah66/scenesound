"""Local retrieval adapted from Class 2 / Class 3 text-feature demos.
"""

import csv
import re
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def preprocess_text(text: str) -> str:
    """Normalize a retrieval copy, while leaving the original prompt untouched.

    Adapted from Class 2 section 2.2 and Class 3 section 3.1.2.
    Keep digits, apostrophes, and stop words for scene descriptions.
    """
    text = text.lower().replace("’", "'")
    # Replace punctuation with spaces so adjacent words are not joined together.
    text = re.sub(r"[^\w\s']", " ", text)
    return " ".join(text.split())


def load_sound_descriptions(path: str | Path) -> list[dict]:
    """Read the team's small collection of text descriptions."""
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        required = {"id", "audio_type", "description"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CSV needs id, audio_type, and description columns.")
        records = [
            {
                "id": (row.get("id") or "").strip(),
                "audio_type": (row.get("audio_type") or "").strip(),
                "description": (row.get("description") or "").strip(),
            }
            for row in reader
        ]
    if not records or any(not row["description"].strip() for row in records):
        raise ValueError("Provide at least one record and no empty descriptions.")
    if any(not row["id"] for row in records):
        raise ValueError("Each sound description needs a nonempty id.")

    valid_types = {"Ambience", "Sound effect", "Instrumental music"}
    if any(row["audio_type"] not in valid_types for row in records):
        raise ValueError(
            "Audio types must be Ambience, Sound effect, or Instrumental music."
        )
    if len({row["id"] for row in records}) != len(records):
        raise ValueError("Each sound description needs a unique id.")
    return records


def retrieve_examples(
    scene: str, records: list[dict], audio_type: str, top_k: int = 3
) -> list[dict]:
    """Rank text examples by lexical similarity, not by audio quality."""
    if not scene.strip():
        raise ValueError("Please enter a scene description.")
    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    # Only compare references in the requested audio category.
    candidates = [row for row in records if row["audio_type"] == audio_type]
    if not candidates:
        return []

    # Represent descriptions using individual words and two-word phrases.
    vectorizer = TfidfVectorizer(
        preprocessor=preprocess_text,
        lowercase=False,  # The custom preprocessor already lowercases text.
        ngram_range=(1, 2),
        stop_words=None,
        
    )
    # Learn the vocabulary and TF-IDF weights from the reference descriptions.
    document_vectors = vectorizer.fit_transform(
        row["description"] for row in candidates
    )
    
    # Represent the user's scene using the same vocabulary and weights.
    query_vector = vectorizer.transform([scene])
    
    # Compare the scene with each reference and rank the closest matches first.
    scores = cosine_similarity(query_vector, document_vectors).ravel()
    ranked = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)

    # Return up to top_k references that share vocabulary with the scene.
    return [
        {**candidates[i], "score": float(scores[i])}
        for i in ranked
        if scores[i] > 0
    ][:top_k]
