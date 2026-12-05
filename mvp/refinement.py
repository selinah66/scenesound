"""Conversational feedback interpretation with rule-based fallback and optional modular LLM support."""

from __future__ import annotations

import json
import re

from mvp.iteration import (
    build_revised_prompt,
    has_actionable_feedback,
    merge_preferences,
    normalize_feedback,
)

QUICK_SUGGESTIONS = [
    "More realistic",
    "More cinematic",
    "Less intense",
    "More immersive",
    "Softer ambience",
    "Clearer sound effects",
]

_KEEP_BUT_PATTERN = re.compile(
    r"\bkeep\s+(?:the\s+)?([^,.;]+?)(?:\s+but\s+|\s+and\s+(?:remove|reduce|drop)\b)",
    flags=re.IGNORECASE,
)
_REMOVE_PATTERN = re.compile(
    r"\b(?:remove|exclude|avoid|without|no|cut)\s+(?:the\s+)?([^,.;]+)",
    flags=re.IGNORECASE,
)


def _extract_keep_and_exclude(text: str) -> tuple[str, str]:
    keeps: list[str] = []
    excludes: list[str] = []

    keep_match = _KEEP_BUT_PATTERN.search(text)
    if keep_match:
        keeps.append(keep_match.group(1).strip())

    for match in _REMOVE_PATTERN.finditer(text):
        phrase = match.group(1).strip()
        # Avoid capturing long trailing clauses past "around ..." or similar if very long.
        if phrase and len(phrase.split()) <= 8:
            excludes.append(phrase)

    return "; ".join(keeps), "; ".join(excludes)


def interpret_feedback_rule_based(
    message: str,
    current_prompt: str,
    *,
    prior_preferences: dict | None = None,
    target_duration: int | None = None,
) -> dict:
    """Interpret natural-language playback feedback deterministically without external API calls."""
    text = str(message or "").strip()
    if not text:
        raise ValueError("Enter a refinement instruction before drafting changes.")

    lowered = text.lower()
    intensity = "Keep as is"
    pacing = "Keep as is"
    tone = "Keep as is"
    tags: list[str] = []

    # Intensity detection
    if any(
        kw in lowered
        for kw in (
            "less intense",
            "softer",
            "quieter",
            "more subtle",
            "gentler",
            "tone down",
            "dial back",
        )
    ):
        intensity = "Softer and more subtle"
    elif any(
        kw in lowered
        for kw in (
            "more intense",
            "more dramatic",
            "stronger",
            "punchier",
            "more cinematic",
            "bigger",
        )
    ):
        intensity = "More intense and dramatic"

    # Pacing / density detection
    if any(
        kw in lowered
        for kw in (
            "too busy",
            "simplify",
            "simpler",
            "sparser",
            "slower",
            "less cluttered",
            "fewer sounds",
            "calm down",
        )
    ):
        pacing = "Slower and sparser"
        tags.append("Reduce background clutter or muddiness")
    elif any(kw in lowered for kw in ("faster", "busier", "more active", "more movement")):
        pacing = "Faster and busier"

    # Tone / spatial / clarity detection
    if any(kw in lowered for kw in ("warmer", "darker", "deeper", "lower-pitched", "less harsh")):
        tone = "Darker, warmer, and lower-pitched"
    elif any(
        kw in lowered
        for kw in ("brighter", "crisper", "clearer", "sharper", "more realistic", "more detail")
    ):
        tone = "Brighter, crisper, and higher-detailed"

    if any(kw in lowered for kw in ("closer", "louder", "bring forward", "clearer sound effects")):
        tags.append("Bring foreground sounds closer")
    if any(kw in lowered for kw in ("further", "distant", "background", "softer ambience")):
        tags.append("Push background elements further back")
    if any(kw in lowered for kw in ("immersive", "spacious", "outdoor space", "room", "reverb")):
        tags.append("Add more natural room or outdoor space")
    if any(kw in lowered for kw in ("drier", "tighter", "less reverb", "close mic")):
        tags.append("Make the sound drier and tighter")
    if any(kw in lowered for kw in ("no music", "no vocals", "non-musical", "no speech")):
        tags.append("Keep strictly non-musical / no vocals")

    keep_note, exclude_note = _extract_keep_and_exclude(text)

    structured = normalize_feedback(
        {
            "intensity": intensity,
            "pacing": pacing,
            "tone": tone,
            "tags": tags,
            "keep": keep_note,
            "change": text,
            "exclude": exclude_note,
        }
    )

    if not has_actionable_feedback(structured):
        structured["change"] = text

    merged = merge_preferences(prior_preferences, structured)
    revised_prompt = build_revised_prompt(
        current_prompt,
        structured,
        target_duration=target_duration,
        prior_preferences=prior_preferences,
    )

    summary_parts: list[str] = [f"Applied instruction: \"{text}\"."]
    if intensity != "Keep as is":
        summary_parts.append(f"Adjusted intensity to **{intensity.lower()}**.")
    if pacing != "Keep as is":
        summary_parts.append(f"Adjusted pacing to **{pacing.lower()}**.")
    if tone != "Keep as is":
        summary_parts.append(f"Shifted tone to **{tone.lower()}**.")
    if keep_note:
        summary_parts.append(f"Preserving **{keep_note}**.")
    if exclude_note:
        summary_parts.append(f"Filtering out **{exclude_note}**.")
    if merged.get("keeps") and not keep_note:
        summary_parts.append(f"Retaining earlier preference(s): {'; '.join(merged['keeps'])}.")

    return {
        "structured_feedback": structured,
        "merged_preferences": merged,
        "revised_prompt": revised_prompt,
        "assistant_summary": " ".join(summary_parts),
        "interpreter_mode": "rule_based",
        "fallback_reason": None,
    }


def interpret_feedback_with_llm(
    message: str,
    current_prompt: str,
    *,
    api_key: str | None,
    enabled: bool = False,
    model: str = "gemini-2.5-flash",
    prior_preferences: dict | None = None,
    target_duration: int | None = None,
) -> dict:
    """Optional modular frontier-LLM interpreter (Gemini) with safe fallback to rule-based mode."""
    if not enabled or not str(api_key or "").strip():
        result = interpret_feedback_rule_based(
            message,
            current_prompt,
            prior_preferences=prior_preferences,
            target_duration=target_duration,
        )
        result["fallback_reason"] = (
            "Frontier LLM refinement is disabled or unconfigured; using offline rule-based interpreter."
        )
        return result

    try:
        from google import genai
    except ImportError:
        result = interpret_feedback_rule_based(
            message,
            current_prompt,
            prior_preferences=prior_preferences,
            target_duration=target_duration,
        )
        result["fallback_reason"] = (
            "google-genai package not installed; using offline rule-based interpreter."
        )
        return result

    instruction = (
        "You are an AI sound design assistant. Given the current audio prompt, retained user "
        "preferences, and the user's latest feedback, return ONLY valid JSON with keys: "
        "intensity ('Keep as is' | 'Softer and more subtle' | 'More intense and dramatic'), "
        "pacing ('Keep as is' | 'Slower and sparser' | 'Faster and busier'), "
        "tone ('Keep as is' | 'Darker, warmer, and lower-pitched' | 'Brighter, crisper, and higher-detailed'), "
        "keep (string), change (string), exclude (string), summary (1-2 sentence user-friendly summary)."
    )
    payload = {
        "current_prompt": current_prompt,
        "prior_preferences": prior_preferences or {},
        "latest_feedback": str(message).strip(),
    }

    try:
        client = genai.Client(api_key=str(api_key).strip())
        response = client.models.generate_content(
            model=model,
            contents=f"{instruction}\n\nInput:\n{json.dumps(payload)}",
        )
        parsed = json.loads((response.text or "").strip().strip("`").removeprefix("json").strip())
        structured = normalize_feedback(
            {
                "intensity": parsed.get("intensity"),
                "pacing": parsed.get("pacing"),
                "tone": parsed.get("tone"),
                "keep": parsed.get("keep"),
                "change": parsed.get("change") or str(message).strip(),
                "exclude": parsed.get("exclude"),
            }
        )
        merged = merge_preferences(prior_preferences, structured)
        revised_prompt = build_revised_prompt(
            current_prompt,
            structured,
            target_duration=target_duration,
            prior_preferences=prior_preferences,
        )
        return {
            "structured_feedback": structured,
            "merged_preferences": merged,
            "revised_prompt": revised_prompt,
            "assistant_summary": str(parsed.get("summary") or f"Refined based on: {message}").strip(),
            "interpreter_mode": "llm",
            "fallback_reason": None,
        }
    except Exception:
        result = interpret_feedback_rule_based(
            message,
            current_prompt,
            prior_preferences=prior_preferences,
            target_duration=target_duration,
        )
        result["fallback_reason"] = (
            "LLM interpretation unavailable; fell back to offline rule-based interpreter."
        )
        return result


def interpret_conversational_feedback(
    message: str,
    current_prompt: str,
    *,
    prior_preferences: dict | None = None,
    target_duration: int | None = None,
    llm_enabled: bool = False,
    llm_api_key: str | None = None,
) -> dict:
    """Interpret user feedback via optional LLM if enabled, otherwise via offline rule-based mode."""
    if llm_enabled and str(llm_api_key or "").strip():
        return interpret_feedback_with_llm(
            message,
            current_prompt,
            api_key=llm_api_key,
            enabled=True,
            prior_preferences=prior_preferences,
            target_duration=target_duration,
        )
    return interpret_feedback_rule_based(
        message,
        current_prompt,
        prior_preferences=prior_preferences,
        target_duration=target_duration,
    )
