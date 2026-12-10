"""Prototype 2 helpers: structured post-playback feedback, cumulative preference retention, and version tracking."""

from __future__ import annotations

import re
from datetime import datetime

MAX_PROMPT_LENGTH = 10000
REVISION_HEADER = "Revision guidance from playback feedback:"

INTENSITY_OPTIONS = [
    "Keep as is",
    "Softer and more subtle",
    "More intense and dramatic",
]

PACING_OPTIONS = [
    "Keep as is",
    "Slower and sparser",
    "Faster and busier",
]

TONE_OPTIONS = [
    "Keep as is",
    "Darker, warmer, and lower-pitched",
    "Brighter, crisper, and higher-detailed",
]

REFINEMENT_TAGS = [
    "Bring foreground sounds closer",
    "Push background elements further back",
    "Reduce background clutter or muddiness",
    "Add more natural room or outdoor space",
    "Make the sound drier and tighter",
    "Strengthen emotional mood contrast",
    "Keep strictly non-musical / no vocals",
]

RATING_LABELS = {
    1: "1 - Far from scene",
    2: "2 - Needs major changes",
    3: "3 - Partially fits",
    4: "4 - Close, minor tweaks",
    5: "5 - Great fit",
}

_REVISION_BLOCK_RE = re.compile(
    rf"\n*{re.escape(REVISION_HEADER)}\n.*\Z",
    flags=re.DOTALL,
)
_DURATION_LINE_RE = re.compile(r"(?m)^Target duration:\s*\d+\s*seconds\.$")


def _clean_text(value: object) -> str:
    return str(value or "").strip()


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = _clean_text(item)
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def normalize_feedback(feedback: dict | None) -> dict:
    """Return a normalized feedback dictionary with consistent keys."""
    raw = feedback or {}
    tags = _dedupe_preserve_order([_clean_text(tag) for tag in raw.get("tags", [])])

    rating_raw = raw.get("rating")
    rating = int(rating_raw) if isinstance(rating_raw, int) and 1 <= rating_raw <= 5 else None

    return {
        "rating": rating,
        "intensity": _clean_text(raw.get("intensity")) or "Keep as is",
        "pacing": _clean_text(raw.get("pacing")) or "Keep as is",
        "tone": _clean_text(raw.get("tone")) or "Keep as is",
        "tags": tags,
        "keep": _clean_text(raw.get("keep")),
        "change": _clean_text(raw.get("change")),
        "exclude": _clean_text(raw.get("exclude")),
    }


def has_actionable_feedback(feedback: dict | None) -> bool:
    """Return True when the user specified at least one concrete change, keep, or exclusion."""
    clean = normalize_feedback(feedback)
    return any(
        [
            clean["intensity"] != "Keep as is",
            clean["pacing"] != "Keep as is",
            clean["tone"] != "Keep as is",
            bool(clean["tags"]),
            bool(clean["keep"]),
            bool(clean["change"]),
            bool(clean["exclude"]),
        ]
    )


def merge_preferences(prior_preferences: dict | None, new_feedback: dict | None) -> dict:
    """Merge new round feedback with retained preferences, overriding conflicting axes."""
    prior = prior_preferences or {}
    clean = normalize_feedback(new_feedback)

    merged_intensity = (
        clean["intensity"]
        if clean["intensity"] != "Keep as is"
        else _clean_text(prior.get("intensity")) or "Keep as is"
    )
    merged_pacing = (
        clean["pacing"]
        if clean["pacing"] != "Keep as is"
        else _clean_text(prior.get("pacing")) or "Keep as is"
    )
    merged_tone = (
        clean["tone"]
        if clean["tone"] != "Keep as is"
        else _clean_text(prior.get("tone")) or "Keep as is"
    )

    # Resolve conflicting spatial/space tags if the latest round reverses them.
    prior_tags = list(prior.get("tags", []))
    if "Make the sound drier and tighter" in clean["tags"]:
        prior_tags = [t for t in prior_tags if t != "Add more natural room or outdoor space"]
    if "Add more natural room or outdoor space" in clean["tags"]:
        prior_tags = [t for t in prior_tags if t != "Make the sound drier and tighter"]
    merged_tags = _dedupe_preserve_order(prior_tags + clean["tags"])

    prior_keeps = list(prior.get("keeps", []))
    if clean["keep"]:
        prior_keeps.append(clean["keep"])
    # If the user now explicitly excludes something previously kept, drop conflicting keep note.
    exclude_lower = clean["exclude"].lower()
    if exclude_lower:
        prior_keeps = [k for k in prior_keeps if exclude_lower not in k.lower()]
    merged_keeps = _dedupe_preserve_order(prior_keeps)

    prior_changes = list(prior.get("changes", []))
    if clean["change"]:
        prior_changes.append(clean["change"])
    # Keep up to the 4 most recent refinement directives so prompts remain concise and focused.
    merged_changes = _dedupe_preserve_order(prior_changes)[-4:]

    prior_excludes = list(prior.get("excludes", []))
    if clean["exclude"]:
        prior_excludes.append(clean["exclude"])
    merged_excludes = _dedupe_preserve_order(prior_excludes)

    return {
        "intensity": merged_intensity,
        "pacing": merged_pacing,
        "tone": merged_tone,
        "tags": merged_tags,
        "keeps": merged_keeps,
        "changes": merged_changes,
        "excludes": merged_excludes,
    }


def summarize_feedback(feedback: dict | None) -> str:
    """Produce a concise one-line summary of structured playback feedback."""
    clean = normalize_feedback(feedback)
    parts: list[str] = []

    if clean["rating"] is not None:
        parts.append(f"Fit {clean['rating']}/5")
    for label, key in (("Intensity", "intensity"), ("Pacing", "pacing"), ("Tone", "tone")):
        if clean[key] != "Keep as is":
            parts.append(f"{label}: {clean[key]}")
    if clean["tags"]:
        parts.append(", ".join(clean["tags"]))
    if clean["keep"]:
        parts.append(f"Keep: {clean['keep']}")
    if clean["change"]:
        parts.append(f"Change: {clean['change']}")
    if clean["exclude"]:
        parts.append(f"Avoid: {clean['exclude']}")

    return " | ".join(parts) if parts else "No specific adjustments recorded"


def strip_revision_guidance(prompt: str) -> str:
    """Remove any prior Revision guidance section while preserving base prompt edits."""
    return _REVISION_BLOCK_RE.sub("", str(prompt or "").strip()).strip()


def build_revised_prompt(
    base_prompt: str,
    feedback: dict,
    *,
    target_duration: int | None = None,
    prior_preferences: dict | None = None,
) -> str:
    """Apply feedback to a prompt while retaining non-conflicting prior preferences."""
    cleaned_base = strip_revision_guidance(base_prompt)
    if not cleaned_base:
        raise ValueError("Start from a nonempty prompt before building a revision.")

    clean_fb = normalize_feedback(feedback)
    if not has_actionable_feedback(clean_fb):
        raise ValueError(
            "Select at least one adjustment or enter keep/change/exclude notes to revise the prompt."
        )

    if target_duration is not None:
        if isinstance(target_duration, bool) or target_duration < 1:
            raise ValueError("Target duration must be positive.")
        if _DURATION_LINE_RE.search(cleaned_base):
            cleaned_base = _DURATION_LINE_RE.sub(
                f"Target duration: {int(target_duration)} seconds.",
                cleaned_base,
            )
        else:
            cleaned_base = f"{cleaned_base}\nTarget duration: {int(target_duration)} seconds."

    merged = (
        merge_preferences(prior_preferences, clean_fb)
        if prior_preferences is not None
        else merge_preferences(None, clean_fb)
    )

    revision_lines = [REVISION_HEADER]
    if merged["keeps"]:
        revision_lines.append(
            f"- Preserve from previous version: {'; '.join(merged['keeps'])}"
        )

    adjustments: list[str] = []
    if merged["intensity"] != "Keep as is":
        adjustments.append(f"make intensity {merged['intensity'].lower()}")
    if merged["pacing"] != "Keep as is":
        adjustments.append(f"make pacing {merged['pacing'].lower()}")
    if merged["tone"] != "Keep as is":
        adjustments.append(f"shift overall tone to be {merged['tone'].lower()}")
    if adjustments:
        revision_lines.append(f"- Mix and dynamics: {'; '.join(adjustments)}.")

    for tag in merged["tags"]:
        revision_lines.append(f"- Focus: {tag}.")

    if merged["changes"]:
        if len(merged["changes"]) == 1:
            revision_lines.append(f"- Specific change requested: {merged['changes'][0]}")
        else:
            prior_notes = "; ".join(merged["changes"][:-1])
            latest_note = merged["changes"][-1]
            revision_lines.append(f"- Retained refinements: {prior_notes}")
            revision_lines.append(f"- Latest change requested: {latest_note}")

    if merged["excludes"]:
        revision_lines.append(f"- Avoid or remove: {'; '.join(merged['excludes'])}")

    revised = f"{cleaned_base}\n\n" + "\n".join(revision_lines)
    if len(revised) > MAX_PROMPT_LENGTH:
        raise ValueError(
            f"Revised prompt is {len(revised)} characters, exceeding the {MAX_PROMPT_LENGTH}-character limit."
        )
    return revised


def create_version_record(
    *,
    version: int,
    data: bytes,
    prompt: str,
    duration: int,
    scene: str,
    mood: str,
    audio_type: str,
    signature: tuple,
    source: str,
    generation_id: str | None = None,
    parent_version: int | None = None,
    parent_version_id: str | None = None,
    feedback_from_parent: dict | None = None,
    preferences_snapshot: dict | None = None,
    status: str = "completed",
) -> dict:
    """Create a normalized session-state record for one generated or demo audio version."""
    if version < 1:
        raise ValueError("Version number must be at least 1.")
    if not data:
        raise ValueError("Audio bytes cannot be empty.")

    return {
        "version": version,
        "name": f"v{version} · {mood}" if mood else f"Version {version}",
        "created_at": datetime.now().strftime("%H:%M:%S"),
        "parent_version": parent_version,
        "parent_version_id": parent_version_id,
        "prompt": prompt,
        "duration": duration,
        "scene": scene,
        "mood": mood,
        "audio_type": audio_type,
        "signature": signature,
        "source": source,
        "status": status,
        "generation_id": generation_id,
        "feedback_from_parent": (
            normalize_feedback(feedback_from_parent) if feedback_from_parent else None
        ),
        "preferences_snapshot": preferences_snapshot or {},
        "feedback_given": None,
        "data": data,
        "filename": f"scenesound_v{version}.mp3",
        "mime": "audio/mpeg",
    }


def build_iteration_report(
    versions: list[dict],
    preferred_version: int | None = None,
) -> str:
    """Format the full iteration history and feedback trail as a downloadable Markdown log."""
    lines = ["# SceneSound Iteration Log", ""]
    if preferred_version is not None:
        lines.append(f"**Selected preferred version:** v{preferred_version}")
        lines.append("")

    if not versions:
        lines.append("No audio versions recorded yet.")
        return "\n".join(lines)

    for item in versions:
        ver = item["version"]
        parent = item.get("parent_version")
        origin = f"Revised from v{parent}" if parent else "Initial draft"
        source_label = (
            "Stable Audio 3.0 API"
            if item.get("source") == "generated"
            else "Offline Demo (data/test_audio.mp3)"
        )
        lines.append(f"## Version {ver} ({origin})")
        lines.append(
            f"- **Created:** {item.get('created_at', 'unknown')} | "
            f"**Source:** {source_label} | **Status:** {item.get('status', 'completed')} | "
            f"**Duration:** {item.get('duration')}s"
        )
        lines.append(
            f"- **Scene settings:** {item.get('audio_type')} | Mood: {item.get('mood')}"
        )
        if item.get("feedback_from_parent"):
            lines.append(
                f"- **Feedback applied to create v{ver}:** "
                f"{summarize_feedback(item['feedback_from_parent'])}"
            )
        if item.get("feedback_given"):
            lines.append(
                f"- **Review recorded on v{ver}:** "
                f"{summarize_feedback(item['feedback_given'])}"
            )
        lines.extend(["", "**Prompt:**", "```text", item.get("prompt", ""), "```", ""])

    return "\n".join(lines)
