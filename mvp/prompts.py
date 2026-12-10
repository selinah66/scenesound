"""Build, enhance, clarify, and validate transparent prompts for SceneSound."""

import re

MAX_PROMPT_LENGTH = 10000
MIN_DURATION = 5
MAX_DURATION = 20

# Adapted from Prototype 1 (mvp/layers.py QUALITIES) for each MVP audio type.
PERFORMANCE_QUALITIES = {
    "Ambience": [
        "Sparse, soft and distant",
        "Steady and textured",
        "Dense, close and turbulent",
    ],
    "Sound effect": [
        "Slow, light and distant",
        "Measured, clear and close",
        "Quick, sharp and insistent",
    ],
    "Instrumental music": [
        "Spacious, sustained notes",
        "A measured rhythmic pulse",
        "Tightly spaced, urgent pulses",
    ],
}

INTENSITY_LEVELS = {
    0: "Subtle",
    1: "Balanced",
    2: "Intense",
}

_EXCLUSION_RE = re.compile(
    r"\b(?:no|without|exclude|avoid|omit|don't\s+(?:add|include|use)|do\s+not\s+(?:add|include|use))\s+([^,.;\n]+)",
    flags=re.IGNORECASE,
)
_AUDIO_CONFLICTS = {
    "Instrumental music": re.compile(r"\b(?:no|without|avoid|exclude)\s+(?:any\s+)?music\b", re.I),
    "Ambience": re.compile(r"\b(?:no|without|avoid|exclude)\s+(?:any\s+)?ambien(?:ce|t)\b", re.I),
    "Sound effect": re.compile(r"\b(?:no|without|avoid|exclude)\s+(?:any\s+)?(?:sound\s+effects?|sfx|foley)\b", re.I),
}
_PLACEHOLDER_RE = re.compile(r"\[(?:insert|todo|placeholder|describe)[^\]]*\]", re.I)


def analyze_scene_direction(scene: str, audio_type: str = "Ambience") -> dict:
    """Inspect a scene description for exclusions, conflicts, and clarification opportunities.

    Adapted from Prototype 1's scene-direction.js intent analysis.
    """
    text = str(scene or "").strip()
    words = text.split()
    exclusions: list[str] = []
    seen: set[str] = set()
    for match in _EXCLUSION_RE.finditer(text):
        phrase = match.group(1).strip()
        key = phrase.lower()
        if phrase and len(phrase.split()) <= 8 and key not in seen:
            seen.add(key)
            exclusions.append(phrase)

    clarifications: list[str] = []
    if not text:
        clarifications.append("Describe the setting and key sounds you want to hear.")
    else:
        if len(words) < 5:
            clarifications.append(
                "Your description is brief—add setting details (indoor/outdoor, weather, distance) or specific sound sources."
            )
        conflict_re = _AUDIO_CONFLICTS.get(audio_type)
        if conflict_re and conflict_re.search(text):
            clarifications.append(
                f"Your scene mentions excluding {audio_type.lower()}, which conflicts with the selected Audio type ({audio_type})."
            )
        if not exclusions:
            clarifications.append(
                "Optional: clarify anything to avoid (e.g., 'no vocals', 'no traffic', or 'no music')."
            )

    return {
        "exclusions": exclusions,
        "clarifications": clarifications,
        "word_count": len(words),
    }


def resolve_mood_text(mood: str, custom_mood: str = "") -> str:
    """Resolve preset or custom mood into a single clean label."""
    custom = str(custom_mood or "").strip()
    base = str(mood or "").strip()
    if base.lower() == "custom":
        return custom
    if custom:
        return f"{base} ({custom})" if base else custom
    return base


def build_prompt(
    scene: str,
    mood: str,
    audio_type: str,
    duration: int,
    examples: list[dict],
    *,
    custom_mood: str = "",
    intensity: int | None = None,
    enhancement_notes: str = "",
) -> str:
    """Combine scene, mood (preset or custom), intensity, clarification notes, and references.

    Backward compatible with the 5-argument MVP signature. Does not call external APIs.
    """
    scene_text = str(scene or "").strip()
    mood_text = resolve_mood_text(mood, custom_mood)
    if not scene_text:
        raise ValueError("Please enter a scene description.")
    if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
        raise ValueError("Duration must be positive.")

    formats = {
        "Ambience": (
            "Create a cohesive environmental soundscape. Do not add music or "
            "intelligible speech unless the scene explicitly calls for it."
        ),
        "Sound effect": (
            "Create a focused sound effect (SFX) that fits the described scene. "
            "Do not add music or intelligible speech unless explicitly requested."
        ),
        "Instrumental music": (
            "Create instrumental music with no intelligible vocals, shaped to "
            "fit the described scene."
        ),
    }
    if audio_type not in formats:
        raise ValueError("Choose Ambience, Sound effect, or Instrumental music.")

    lines = [
        formats[audio_type],
        f"Scene: {scene_text}",
    ]
    if mood_text:
        lines.append(f"Intended mood: {mood_text}.")
    if intensity is not None:
        if intensity not in (0, 1, 2):
            raise ValueError("Choose a valid intensity level (0, 1, or 2).")
        lines.append(f"Performance & texture: {PERFORMANCE_QUALITIES[audio_type][intensity]}.")
    lines.append(f"Target duration: {duration} seconds.")

    notes = str(enhancement_notes or "").strip()
    if notes:
        lines.append(f"Clarification & focus: {notes}")

    direction = analyze_scene_direction(scene_text, audio_type)
    if direction["exclusions"]:
        lines.append(f"Explicit exclusions: {', '.join(direction['exclusions'])}.")

    descriptions = [
        str(row.get("description", "")).strip()
        for row in (examples or [])
        if str(row.get("description", "")).strip()
    ]
    if descriptions:
        lines.extend(
            [
                "Use these user-selected sound references as inspiration for "
                "texture, ambience, and sound character; do not reproduce them "
                "literally unless they fit the scene:",
                *[f"- {description}" for description in descriptions],
            ]
        )

    lines.append(
        "Keep the result coherent and appropriate to the scene. Preserve the "
        "user's stated details and exclusions."
    )
    prompt = "\n".join(lines)
    if len(prompt) > MAX_PROMPT_LENGTH:
        raise ValueError(
            f"Prompt is {len(prompt)} characters, exceeding the {MAX_PROMPT_LENGTH}-character limit."
        )
    # Duration must ALSO be supplied as a separate API parameter at generation.
    return prompt


def validate_prompt(prompt: str | None, duration: int) -> dict:
    """Validate prompt and duration against generation infrastructure constraints."""
    errors: list[str] = []
    warnings: list[str] = []

    if prompt is not None and not isinstance(prompt, str):
        errors.append('The generation prompt must be text.')

    text = "" if prompt is None else str(prompt)
    stripped = text.strip()
    if not stripped:
        errors.append("Enter a non-empty generation prompt before generating audio.")
    elif len(text) > MAX_PROMPT_LENGTH:
        errors.append(
            f"Prompt is {len(text)} characters; keep it under {MAX_PROMPT_LENGTH} characters."
        )
    elif len(stripped) < 20:
        warnings.append("Prompt is very short; adding setting or acoustic details usually improves results.")

    if _PLACEHOLDER_RE.search(text):
        warnings.append("Prompt appears to contain placeholder brackets ([...]); review before generating.")

    if isinstance(duration, bool) or not isinstance(duration, int) or not (MIN_DURATION <= duration <= MAX_DURATION):
        errors.append(f"Duration must be between {MIN_DURATION} and {MAX_DURATION} seconds.")

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
    }
