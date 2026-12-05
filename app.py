"""
SceneSound Studio — Prototype 2: Conversational Audio Refinement
Run with:  python3 -m streamlit run app.py --server.port 8502
"""

from __future__ import annotations

import base64
import copy
import html
import re
import textwrap
from pathlib import Path

import streamlit as st

from mvp.audio import StableAudioError, fetch_audio_result, start_audio_generation
from mvp.iteration import (
    build_iteration_report,
    build_revised_prompt,
    create_version_record,
    has_actionable_feedback,
    merge_preferences,
    normalize_feedback,
    summarize_feedback,
    INTENSITY_OPTIONS,
    PACING_OPTIONS,
    TONE_OPTIONS,
    REFINEMENT_TAGS,
    RATING_LABELS,
)
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.prompts import build_prompt
from mvp.refinement import interpret_conversational_feedback, QUICK_SUGGESTIONS
from mvp.safeguards import (
    get_bool_config,
    get_config_value,
    reserve_live_access,
    reserve_llm_access,
)
from mvp.studio_player import render_studio_player
from mvp.studio_theme import build_hero_html, build_inspiration_gallery_html
from mvp.video_utils import MAX_INLINE_PREVIEW_BYTES, inspect_video_bytes

# ── Paths ───────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parent
DATA_PATH = REPO_ROOT / "data" / "sound_descriptions.csv"
TEST_AUDIO_PATH = REPO_ROOT / "data" / "test_audio.mp3"

MODE_DEMO = "Offline Demo"
MODE_LIVE = "Live Stable Audio"

# ── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SceneSound — AI Sound Design Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ─── Design tokens ─── */
:root {
  --bg-base:    #0C0D12;
  --bg-surface: #12141C;
  --bg-card:    #161822;
  --bg-hover:   #1E202E;
  --accent:     #8B5CF6;
  --accent-dim: rgba(139,92,246,.18);
  --accent-border: rgba(139,92,246,.30);
  --text-primary:   #F3F4F6;
  --text-secondary: #9CA3AF;
  --text-muted:     #6B7280;
  --success:  #34D399;
  --warning:  #FBBF24;
  --danger:   #F87171;
  --radius:   12px;
  --radius-sm: 8px;
}

/* ─── Base ─── */
html, body, [data-testid="stAppViewContainer"] {
  background:
    radial-gradient(ellipse 85% 42% at 50% -8%, rgba(124, 58, 237, 0.16), transparent 68%),
    radial-gradient(ellipse 45% 30% at 88% 12%, rgba(99, 102, 241, 0.08), transparent 65%),
    var(--bg-base) !important;
  color: var(--text-primary) !important;
  overflow-x: hidden;
}
[data-testid="stHeader"] {
  background: transparent !important;
  height: 2.5rem !important;
}
[data-testid="stToolbar"] {
  display: none !important;
}
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #131520 0%, #0E1017 100%) !important;
  border-right: 1px solid rgba(255,255,255,.07) !important;
}
.block-container,
[data-testid="stMainBlockContainer"] {
  max-width: 1360px !important;
  margin: 0 auto !important;
  padding: 0.25rem 28px 40px !important;
}

/* ─── Typography ─── */
h1,h2,h3,h4,h5,h6 { color: var(--text-primary) !important; }
p, li, span { color: var(--text-secondary); }

/* ─── Buttons ─── */
.stButton > button,
.stDownloadButton > button {
  background: linear-gradient(135deg, #8B5CF6, #6D28D9) !important;
  color: #FFFFFF !important;
  border: 1px solid rgba(196, 181, 253, .28) !important;
  border-radius: var(--radius-sm) !important;
  padding: 8px 14px !important;
  font-weight: 600 !important;
  font-size: 13px !important;
  line-height: 1.3 !important;
  white-space: normal !important;
  height: auto !important;
  min-height: 38px !important;
  transition: transform .12s, box-shadow .16s, background .16s, border-color .16s !important;
}
.stButton > button:hover,
.stDownloadButton > button:hover {
  transform: translateY(-1px) !important;
  background: linear-gradient(135deg, #9333EA, #7C3AED) !important;
  box-shadow: 0 6px 20px rgba(139,92,246,.38) !important;
}
.stButton > button[kind="secondary"],
.stDownloadButton > button {
  background: #1A1D2B !important;
  color: #E5E7EB !important;
  border: 1px solid rgba(255,255,255,.14) !important;
  box-shadow: none !important;
}
.stButton > button[kind="secondary"]:hover,
.stDownloadButton > button:hover {
  background: rgba(139, 92, 246, .18) !important;
  border-color: rgba(167, 139, 250, .48) !important;
  color: #FFFFFF !important;
  box-shadow: 0 4px 14px rgba(139,92,246,.22) !important;
}
.stButton > button:disabled {
  opacity: .42 !important;
  transform: none !important;
  box-shadow: none !important;
}

/* ─── Inputs ─── */
.stTextArea textarea,
.stTextInput input,
.stSelectbox select,
.stSelectbox [data-baseweb="select"] {
  background: #0F1018 !important;
  color: var(--text-primary) !important;
  border: 1px solid rgba(255,255,255,.1) !important;
  border-radius: var(--radius-sm) !important;
}
.stTextArea textarea:focus,
.stTextInput input:focus {
  border-color: var(--accent) !important;
  box-shadow: 0 0 0 3px rgba(139,92,246,.2) !important;
}
.stSlider [data-baseweb="slider"] { margin-top: 4px; }
div[data-testid="stSliderThumb"] { background: var(--accent) !important; }

/* ─── Labels & captions ─── */
.stTextArea label, .stTextInput label, .stSelectbox label,
.stSlider label, .stRadio label, .stMultiSelect label,
.stFileUploader label { color: var(--text-secondary) !important; font-size: 13px !important; }
.stCaption, [data-testid="stCaptionContainer"] { color: var(--text-muted) !important; font-size: 11px !important; }

/* ─── Dividers ─── */
hr, [data-testid="stDivider"] { border-color: rgba(255,255,255,.07) !important; }

/* ─── Alerts ─── */
.stAlert { border-radius: var(--radius-sm) !important; font-size: 13px !important; }
div[data-testid="stSuccess"] { background: rgba(52,211,153,.12) !important; color: #A7F3D0 !important; }
div[data-testid="stInfo"]    { background: rgba(139,92,246,.12) !important; color: #DDD6FE !important; }
div[data-testid="stWarning"] { background: rgba(251,191,36,.1)  !important; color: #FDE68A !important; }
div[data-testid="stError"]   { background: rgba(248,113,113,.12) !important; color: #FECACA !important; }

/* ─── Expander ─── */
details summary { color: var(--text-secondary) !important; font-size: 13px !important; }

/* ─── Custom card helper ─── */
.ss-card {
  background: var(--bg-card);
  border: 1px solid rgba(167,139,250,.14);
  border-radius: var(--radius);
  padding: 20px;
  margin-bottom: 16px;
}
.ss-section-title {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: #A78BFA;
  margin-bottom: 12px;
}
.ss-pill {
  display: inline-block;
  background: var(--accent-dim);
  border: 1px solid var(--accent-border);
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 11px;
  color: #EDE9FE;
  font-weight: 600;
}
.ss-muted { color: var(--text-muted) !important; font-size: 11px !important; }
.ss-chat-user {
  background: linear-gradient(135deg, rgba(139,92,246,.24), rgba(109,40,217,.22));
  border: 1px solid rgba(167,139,250,.28);
  border-radius: 12px 12px 3px 12px;
  padding: 10px 14px;
  margin: 6px 0;
  font-size: 13px;
  line-height: 1.45;
  color: #F5F3FF;
  text-align: right;
  word-break: break-word;
}
.ss-chat-ai {
  background: linear-gradient(180deg, #1A1D2A 0%, #151722 100%);
  border: 1px solid rgba(255,255,255,.09);
  border-radius: 12px 12px 12px 3px;
  padding: 11px 14px;
  margin: 6px 0;
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-primary);
  word-break: break-word;
}
.ss-chat-ai strong { color: #EDE9FE; font-weight: 600; }
.ss-chat-ai .ai-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 5px;
  flex-wrap: wrap;
}
.ss-chat-ai .ai-label {
  font-size: 10px;
  font-weight: 700;
  color: #A78BFA;
  letter-spacing: .08em;
}
.ss-chat-ai .ai-mode-badge {
  font-size: 10px;
  color: #9CA3AF;
  background: rgba(255,255,255,.05);
  border: 1px solid rgba(255,255,255,.08);
  border-radius: 999px;
  padding: 1px 8px;
}
.ss-quick-chip {
  display: inline-block;
  background: var(--bg-hover);
  border: 1px solid rgba(255,255,255,.1);
  border-radius: 999px;
  padding: 4px 12px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  margin: 3px 3px 3px 0;
  transition: border-color .15s, color .15s;
}
.ss-quick-chip:hover { border-color: var(--accent); color: #EDE9FE; }
.ss-version-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  margin-bottom: 4px;
  cursor: pointer;
  transition: background .12s;
}
.ss-version-row:hover, .ss-version-row.active {
  background: var(--accent-dim);
}
.ss-version-row.active { border: 1px solid var(--accent-border); }
.ss-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 4px 14px;
  border-bottom: 1px solid rgba(255,255,255,.08);
  margin-bottom: 20px;
}
.ss-brand-lockup {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}
.ss-wordmark {
  font-size: 28px;
  font-weight: 800;
  color: #FFFFFF;
  letter-spacing: -.03em;
  line-height: 1;
}
.ss-wordmark span {
  background: linear-gradient(135deg, #C4B5FD, #8B5CF6);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}
.ss-attr {
  font-size: 11px;
  color: #9CA3AF;
  background: rgba(255,255,255,.04);
  border: 1px solid rgba(255,255,255,.08);
  border-radius: 999px;
  padding: 4px 12px;
}
.ss-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: #C4B5FD;
  background: rgba(139,92,246,.14);
  border: 1px solid rgba(139,92,246,.28);
  border-radius: 999px;
  padding: 4px 12px;
  margin-bottom: 14px;
}
.ss-hero-title {
  font-size: 42px;
  font-weight: 800;
  color: #FFFFFF;
  letter-spacing: -.03em;
  line-height: 1.08;
  margin-bottom: 12px;
}
.ss-hero-title span {
  background: linear-gradient(135deg, #EDE9FE 0%, #A78BFA 60%, #7C3AED 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}
.ss-hero-sub {
  font-size: 15px;
  line-height: 1.6;
  color: var(--text-secondary);
  max-width: 540px;
  margin-bottom: 8px;
}
.ss-rec-card {
  background: var(--bg-hover);
  border: 1px solid rgba(255,255,255,.08);
  border-radius: var(--radius-sm);
  padding: 10px 12px;
  margin-bottom: 8px;
  cursor: pointer;
  transition: border-color .15s;
}
.ss-rec-card:hover { border-color: var(--accent); }
.ss-rec-score {
  font-size: 11px;
  color: #A78BFA;
  font-weight: 600;
}
.ss-rec-desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}
.ss-step-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--accent);
  color: #FFFFFF;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
}
.ss-how-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 12px;
}
.ss-how-text strong { color: var(--text-primary); font-size: 13px; }
.ss-how-text p { font-size: 12px; color: var(--text-muted); margin: 2px 0 0; }

/* ─── File uploader dark style ─── */
[data-testid="stFileUploader"] {
  background: var(--bg-hover) !important;
  border: 2px dashed rgba(139,92,246,.35) !important;
  border-radius: var(--radius) !important;
}

/* ─── Mobile ─── */
@media (max-width: 768px) {
  .ss-nav { flex-wrap: wrap; gap: 8px; padding: 8px 0 12px; margin-bottom: 14px; }
  .ss-wordmark { font-size: 20px; }
  .ss-hero-title { font-size: 28px; }
  .block-container,
  [data-testid="stMainBlockContainer"] { padding: 0.25rem 12px 32px !important; }
  .stButton > button,
  .stDownloadButton > button { min-height: 40px !important; }
}
</style>
""", unsafe_allow_html=True)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _load_demo_bytes() -> bytes:
    try:
        b = TEST_AUDIO_PATH.read_bytes()
    except OSError as e:
        raise ValueError("Could not read data/test_audio.mp3. Check the file and permissions.") from e
    if not b:
        raise ValueError("The test MP3 is empty. Please use a playable MP3.")
    return b


def _live_enabled() -> bool:
    return get_bool_config("LIVE_GENERATION_ENABLED", default=False)


def _has_api_key() -> bool:
    return bool(get_config_value("STABILITY_API_KEY"))


def _get_api_key() -> str:
    return get_config_value("STABILITY_API_KEY")


def _invite_code() -> str:
    return get_config_value("INVITE_PASSCODE")


def _is_live_mode() -> bool:
    return st.session_state.get("generation_mode") == MODE_LIVE


def _session_gen_count() -> int:
    return len([v for v in st.session_state.get("audio_versions", []) if v.get("source") == "generated"])


def _record_version(*, data, prompt, duration, scene, mood, audio_type, signature,
                    source, generation_id=None, parent_version=None,
                    feedback_from_parent=None, preferences_snapshot=None) -> dict:
    versions = st.session_state.setdefault("audio_versions", [])
    next_v = len(versions) + 1
    if parent_version is not None and feedback_from_parent is not None:
        for existing in versions:
            if existing["version"] == parent_version:
                existing["feedback_given"] = normalize_feedback(feedback_from_parent)
                break
    record = create_version_record(
        version=next_v, data=data, prompt=prompt, duration=duration,
        scene=scene, mood=mood, audio_type=audio_type, signature=signature,
        source=source, generation_id=generation_id, parent_version=parent_version,
        feedback_from_parent=feedback_from_parent, preferences_snapshot=preferences_snapshot,
    )
    versions.append(record)
    st.session_state["active_version"] = next_v
    return record


def _submit_generation(*, mode, prompt, duration, scene, mood, audio_type, signature,
                       parent_version=None, feedback_from_parent=None,
                       preferences_snapshot=None, clear_draft=False) -> bool:
    """Returns True if audio is immediately available (demo), False if job submitted (live)."""
    if mode == MODE_DEMO:
        try:
            demo_bytes = _load_demo_bytes()
            rec = _record_version(
                data=demo_bytes, prompt=prompt, duration=duration, scene=scene,
                mood=mood, audio_type=audio_type, signature=signature,
                source="demo", parent_version=parent_version,
                feedback_from_parent=feedback_from_parent,
                preferences_snapshot=preferences_snapshot,
            )
            if clear_draft:
                for k in ("pending_refinement", "revised_prompt_edit"):
                    st.session_state.pop(k, None)
            st.session_state["status_msg"] = ("success", f"Version {rec['version']} ready — demo audio loaded.")
        except ValueError as e:
            st.session_state["status_msg"] = ("error", str(e))
        return True

    # Live mode — atomically reserve a global quota slot before submitting any paid request
    allowed, reason = reserve_live_access(
        live_enabled=_live_enabled(),
        has_api_key=_has_api_key(),
        invite_passcode=_invite_code(),
        entered_passcode=st.session_state.get("entered_passcode", ""),
        session_count=_session_gen_count(),
        has_pending_job="stable_audio_job_id" in st.session_state,
    )
    if not allowed:
        st.session_state["status_msg"] = ("error", reason)
        return False

    try:
        job_id = start_audio_generation(prompt=prompt, duration=duration, api_key=_get_api_key())
    except (StableAudioError, ValueError) as e:
        st.session_state["status_msg"] = ("error", str(e))
        return False

    st.session_state["stable_audio_job_id"] = job_id
    st.session_state["stable_audio_request"] = dict(
        prompt=prompt, duration=duration, scene=scene, mood=mood,
        audio_type=audio_type, signature=signature, parent_version=parent_version,
        feedback_from_parent=normalize_feedback(feedback_from_parent) if feedback_from_parent else None,
        preferences_snapshot=preferences_snapshot or {},
        clear_draft=clear_draft,
    )
    st.session_state["status_msg"] = ("info", "Generation submitted — this usually takes 20–60 seconds. Click **Check status** to retrieve it.")
    return False


def _poll_live_job(current_signature) -> None:
    if "stable_audio_job_id" not in st.session_state:
        return
    st.info("⏳ Audio generation in progress. Click **Check status** to retrieve it.")
    col_check, col_forget = st.columns([1, 1])
    with col_check:
        if st.button("Check status", key="poll_check"):
            try:
                result = fetch_audio_result(st.session_state["stable_audio_job_id"], _get_api_key())
            except (StableAudioError, ValueError) as e:
                st.error(str(e))
                return
            if result is None:
                st.info("Still generating — check again in a moment.")
                return
            req = st.session_state.pop("stable_audio_request", {})
            rec = _record_version(
                data=result, prompt=req.get("prompt", ""), duration=req.get("duration", 10),
                scene=req.get("scene", ""), mood=req.get("mood", ""),
                audio_type=req.get("audio_type", ""), signature=req.get("signature", current_signature),
                source="generated", generation_id=st.session_state.pop("stable_audio_job_id"),
                parent_version=req.get("parent_version"),
                feedback_from_parent=req.get("feedback_from_parent"),
                preferences_snapshot=req.get("preferences_snapshot", {}),
            )
            if req.get("clear_draft"):
                st.session_state.pop("pending_refinement", None)
                st.session_state.pop("revised_prompt_edit", None)
            st.session_state["status_msg"] = ("success", f"Version {rec['version']} is ready!")
            st.rerun()
    with col_forget:
        with st.expander("Trouble?"):
            st.warning("Forgetting a job does not cancel Stability AI generation.")
            if st.button("Forget this job"):
                st.session_state.pop("stable_audio_job_id", None)
                st.session_state.pop("stable_audio_request", None)
                st.rerun()


def _auto_build_prompt(scene, mood, audio_type, duration, chosen_refs) -> str:
    return build_prompt(scene, mood, audio_type, duration, chosen_refs)


def _run_retrieval(scene, records, audio_type):
    try:
        return retrieve_examples(scene, records, audio_type)
    except ValueError:
        return []


def _render_chat_bubble_html(
    role: str,
    content: str,
    meta_note: str = "",
    meta_title: str = "",
) -> str:
    """Return a safely HTML-escaped chat bubble with clean inline emphasis and no raw Markdown."""
    safe_text = html.escape(str(content or ""), quote=True)
    # Convert escaped **bold** spans to <strong> after html.escape so no raw ** markers appear.
    safe_text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe_text)
    if role == "user":
        return f'<div class="ss-chat-user">{safe_text}</div>'
    badge_html = ""
    if meta_note:
        safe_badge = html.escape(meta_note, quote=True)
        safe_title = html.escape(meta_title, quote=True) if meta_title else safe_badge
        badge_html = f'<span class="ai-mode-badge" title="{safe_title}">{safe_badge}</span>'
    return (
        '<div class="ss-chat-ai">'
        f'<div class="ai-header"><span class="ai-label">SCENESOUND STUDIO</span>{badge_html}</div>'
        f"{safe_text}</div>"
    )


def _restore_version(version_record: dict) -> None:
    """Activate a version for playback/refinement and restore its preference snapshot."""
    st.session_state["active_version"] = version_record["version"]
    st.session_state["cumulative_prefs"] = copy.deepcopy(
        version_record.get("preferences_snapshot") or {}
    )
    st.session_state.pop("pending_refinement", None)
    st.session_state.pop("revised_prompt_edit", None)


def _clear_session_state() -> None:
    """Reset session-scoped audio, video, feedback, and preview state without touching global quota."""
    static_keys = (
        "audio_versions",
        "active_version",
        "pending_refinement",
        "revised_prompt_edit",
        "refinement_instruction",
        "chat_history",
        "cumulative_prefs",
        "stable_audio_job_id",
        "stable_audio_request",
        "input_signature",
        "matches",
        "chosen_ids",
        "prompt_draft",
        "_prompt_draft_edit",
        "scene_input",
        "scene_cache",
        "mood_sel",
        "type_sel",
        "dur_slider",
        "video_bytes",
        "video_mime",
        "video_meta",
        "status_msg",
    )
    for k in static_keys:
        st.session_state.pop(k, None)
    dynamic_prefixes = (
        "rating_v",
        "int_v",
        "pac_v",
        "tone_v",
        "tags_v",
        "keep_v",
        "chg_v",
        "excl_v",
        "ref_",
    )
    for k in list(st.session_state.keys()):
        if k.startswith(dynamic_prefixes):
            st.session_state.pop(k, None)
    st.session_state["video_upload_nonce"] = st.session_state.get("video_upload_nonce", 0) + 1


# ── Navigation bar ───────────────────────────────────────────────────────────
st.markdown("""
<div class="ss-nav">
  <div class="ss-brand-lockup">
    <svg width="34" height="26" viewBox="0 0 34 26" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="ss-wave-grad" x1="0" y1="0" x2="34" y2="26" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#DDD6FE"/>
          <stop offset="55%" stop-color="#8B5CF6"/>
          <stop offset="100%" stop-color="#60A5FA"/>
        </linearGradient>
      </defs>
      <rect x="1" y="9" width="3" height="8" rx="1.5" fill="url(#ss-wave-grad)" opacity="0.7"/>
      <rect x="6" y="5" width="3" height="16" rx="1.5" fill="url(#ss-wave-grad)" opacity="0.88"/>
      <rect x="11" y="1" width="3" height="24" rx="1.5" fill="url(#ss-wave-grad)"/>
      <rect x="16" y="6" width="3" height="14" rx="1.5" fill="url(#ss-wave-grad)" opacity="0.92"/>
      <rect x="21" y="3" width="3" height="20" rx="1.5" fill="url(#ss-wave-grad)"/>
      <rect x="26" y="7" width="3" height="12" rx="1.5" fill="url(#ss-wave-grad)" opacity="0.85"/>
      <rect x="31" y="10" width="3" height="6" rx="1.5" fill="url(#ss-wave-grad)" opacity="0.65"/>
    </svg>
    <div class="ss-wordmark">Scene<span>Sound</span></div>
  </div>
  <div class="ss-attr">Powered by Stability AI · Stable Audio 3.0</div>
</div>
""", unsafe_allow_html=True)

# ── Status flash ─────────────────────────────────────────────────────────────
if "status_msg" in st.session_state:
    kind, msg = st.session_state.pop("status_msg")
    if kind == "success":
        st.success(msg)
    elif kind == "error":
        st.error(msg)
    elif kind == "info":
        st.info(msg)
    elif kind == "warning":
        st.warning(msg)

versions: list[dict] = st.session_state.setdefault("audio_versions", [])
has_audio = bool(versions)

# ── HERO (shown when no audio yet) ───────────────────────────────────────────
if not has_audio:
    st.markdown(build_hero_html(), unsafe_allow_html=True)

# ── Mode selector ────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="ss-section-title">Generation Mode</div>', unsafe_allow_html=True)
    mode = st.radio(
        "Mode",
        [MODE_DEMO, MODE_LIVE],
        index=0,
        key="generation_mode",
        help="Offline Demo uses sample audio so you can explore the full workflow without API costs.",
        label_visibility="collapsed",
    )
    if mode == MODE_LIVE:
        if not _live_enabled():
            st.warning("Live generation is disabled for public access. Configure `LIVE_GENERATION_ENABLED = true` in secrets to unlock it for invited testers.")
        if _invite_code():
            st.text_input("Tester passcode", type="password", key="entered_passcode")
    st.markdown("---")
    st.markdown('<div class="ss-section-title">Session</div>', unsafe_allow_html=True)
    if versions:
        st.metric("Versions created", len(versions))
    if st.button("Clear session", key="clear_session"):
        _clear_session_state()
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# MAIN STUDIO LAYOUT  — three columns once audio exists, two before
# ══════════════════════════════════════════════════════════════════════════════
records = load_sound_descriptions(DATA_PATH)

if has_audio:
    col_scene, col_player, col_refine = st.columns([1.1, 1.3, 1.2], gap="medium")
else:
    col_scene, col_gen_right = st.columns([1.05, 0.95], gap="large")
    with col_gen_right:
        st.markdown(build_inspiration_gallery_html(), unsafe_allow_html=True)

# ═══════════════════════════════════════════
# COLUMN 1 — Scene Workspace
# ═══════════════════════════════════════════
with col_scene:
    st.markdown('<div class="ss-section-title">Scene Workspace</div>', unsafe_allow_html=True)

    # Video upload
    upload_nonce = st.session_state.get("video_upload_nonce", 0)
    video_file = st.file_uploader(
        "Upload a video clip (optional)",
        type=["mp4", "mov", "m4v"],
        key=f"video_upload_{upload_nonce}",
        label_visibility="collapsed",
        help="MP4, MOV, or M4V, ideally 5–30 seconds.",
    )
    if video_file is not None:
        vbytes = video_file.read()
        meta = inspect_video_bytes(
            video_file.name,
            vbytes,
            uploaded_type=getattr(video_file, "type", None),
        )
        st.session_state["video_bytes"] = vbytes
        st.session_state["video_mime"] = meta["mime_type"]
        st.session_state["video_meta"] = meta
        st.video(vbytes, format=meta["mime_type"])
        dur_str = f" · {meta['duration_seconds']}s" if meta["duration_seconds"] else ""
        safe_fmt = html.escape(meta["format"])
        st.markdown(
            f'<div class="ss-muted">{safe_fmt} · {meta["size_mb"]} MB{dur_str}</div>',
            unsafe_allow_html=True,
        )
        if not meta["inline_sync_supported"]:
            st.caption("Clip exceeds 25 MB: shown here in Scene Workspace; inline synced preview in Soundtrack is disabled to keep playback responsive.")
    elif st.session_state.get("video_bytes"):
        saved_meta = st.session_state.get("video_meta") or {}
        st.video(
            st.session_state["video_bytes"],
            format=st.session_state.get("video_mime", saved_meta.get("mime_type", "video/mp4")),
        )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="ss-section-title">Scene Settings</div>', unsafe_allow_html=True)

    scene = st.text_area(
        "Describe the setting and sounds",
        value=st.session_state.get("scene_cache", "A rainy city alley at night with distant traffic."),
        height=90,
        key="scene_input",
        placeholder="e.g. A rainy city alley at night with distant traffic and echoing footsteps.",
    )
    st.session_state["scene_cache"] = scene

    c1, c2 = st.columns(2)
    with c1:
        mood = st.selectbox("Mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent"], key="mood_sel")
    with c2:
        audio_type = st.selectbox("Type", ["Ambience", "Sound effect", "Instrumental music"], key="type_sel")
    duration = st.slider("Duration (s)", 5, 20, 10, key="dur_slider")

    signature = (scene, mood, audio_type, duration)
    if st.session_state.get("input_signature") != signature:
        for k in ("matches", "chosen_ids", "prompt_draft"):
            st.session_state.pop(k, None)
        st.session_state["input_signature"] = signature

    # Sound references (TF-IDF / cosine similarity)
    with st.expander("🔍 Sound references (TF-IDF retrieval)", expanded=not has_audio):
        if st.button("Find matching references", key="find_refs"):
            st.session_state["matches"] = _run_retrieval(scene, records, audio_type)
            st.session_state.pop("chosen_ids", None)

        matches = st.session_state.get("matches", [])
        chosen_refs = []
        if matches:
            st.markdown('<div class="ss-muted">Ranked by TF-IDF cosine similarity · select to include</div>', unsafe_allow_html=True)
            for m in matches:
                score_pct = int(m["score"] * 100)
                checked = st.checkbox(
                    f"**{m['description']}** — {score_pct}% match",
                    key=f"ref_{m['id']}",
                    value=False,
                )
                if checked:
                    chosen_refs.append(m)
        elif "matches" in st.session_state:
            st.info("No vocabulary matches found — you can still generate from your description.")

    # Prompt preview / editor
    with st.expander("✏️ View / edit generation prompt", expanded=False):
        if st.button("Build prompt", key="build_prompt_btn"):
            try:
                st.session_state["prompt_draft"] = _auto_build_prompt(scene, mood, audio_type, duration, chosen_refs)
            except ValueError as e:
                st.error(str(e))
        if "prompt_draft" in st.session_state:
            st.session_state["prompt_draft"] = st.text_area(
                "Generation prompt",
                value=st.session_state["prompt_draft"],
                height=180,
                key="_prompt_draft_edit",
                label_visibility="collapsed",
            )
            st.download_button("⬇ Download prompt", data=st.session_state["prompt_draft"],
                               file_name="scenesound_prompt.txt", mime="text/plain")

    st.markdown("<br>", unsafe_allow_html=True)
    # ── Initial generation button ──
    pending_job = "stable_audio_job_id" in st.session_state
    gen_label = "🎵 Generate Soundtrack" if not has_audio else "🎵 Generate New v1"
    if st.button(gen_label, type="primary", disabled=pending_job, key="gen_initial", use_container_width=True):
        if not scene.strip():
            st.error("Enter a scene description first.")
        else:
            prompt = st.session_state.get("prompt_draft") or _auto_build_prompt(scene, mood, audio_type, duration, chosen_refs)
            if _submit_generation(mode=mode, prompt=prompt, duration=duration, scene=scene,
                                   mood=mood, audio_type=audio_type, signature=signature):
                st.rerun()


    if not has_audio:
        mode_label = (
            "Offline Demo · No API calls or credits used"
            if mode == "Offline Demo"
            else "Live Stable Audio · API credits may be used"
        )
        st.markdown(
            f'<div class="ss-muted" style="margin-top:8px;text-align:center;">{mode_label}</div>',
            unsafe_allow_html=True
        )
        _poll_live_job(signature)



# ═══════════════════════════════════════════
# COLUMN 2 — Soundtrack Workspace (only once audio exists)
# ═══════════════════════════════════════════
if has_audio:
    with col_player:
        version_map = {v["version"]: v for v in versions}
        active_v_num = st.session_state.get("active_version", versions[-1]["version"])
        if active_v_num not in version_map:
            active_v_num = versions[-1]["version"]
        active = version_map[active_v_num]

        st.markdown(
            f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">'
            f'<div class="ss-section-title" style="margin-bottom:0;">Soundtrack</div>'
            f'<span class="ss-pill">Active: v{active_v_num}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Version selector (one-click switch, up to 6 recent versions shown)
        v_nums = [v["version"] for v in versions]
        display_nums = v_nums[-6:] if len(v_nums) > 6 else v_nums
        if len(display_nums) > 1:
            ver_cols = st.columns(len(display_nums))
            for i, v_num in enumerate(display_nums):
                with ver_cols[i]:
                    is_current = v_num == active_v_num
                    if st.button(
                        f"v{v_num}",
                        key=f"ver_btn_{v_num}",
                        type="primary" if is_current else "secondary",
                        use_container_width=True,
                    ):
                        if not is_current:
                            _restore_version(version_map[v_num])
                            st.rerun()

        # Studio player: waveform + optional video sync (enforce 25 MB inline cap)
        video_bytes = st.session_state.get("video_bytes")
        video_meta = st.session_state.get("video_meta") or {}
        inline_video_ok = bool(video_bytes) and video_meta.get(
            "inline_sync_supported",
            len(video_bytes) <= MAX_INLINE_PREVIEW_BYTES if video_bytes else False,
        )
        source_label = (
            "Generated · Stable Audio 3.0" if active["source"] == "generated"
            else f"Demo · data/test_audio.mp3  ·  v{active['version']}"
        )
        render_studio_player(
            audio_bytes=active["data"],
            version=active["version"],
            source_label=source_label,
            video_bytes=video_bytes if inline_video_ok else None,
            video_mime=st.session_state.get("video_mime", "video/mp4"),
            player_id=f"v{active['version']}",
        )
        if video_bytes and not inline_video_ok:
            st.caption("Video exceeds the 25 MB inline sync limit — play the clip in Scene Workspace alongside this audio track.")

        # Version metadata
        parent_str = f"Revised from v{active['parent_version']}" if active.get("parent_version") else "Initial draft"
        if active.get("source") == "demo":
            st.caption(f"⚠️ Demo audio — not AI-generated · {parent_str}")
        else:
            st.caption(f"✅ AI-generated · {parent_str}")

        with st.expander(f"Prompt used for v{active['version']}"):
            st.code(active["prompt"], language="text", wrap_lines=True)

        # Download
        st.download_button(
            f"⬇ Download v{active['version']}",
            data=active["data"],
            file_name=active["filename"],
            mime=active["mime"],
            use_container_width=True,
            key=f"dl_{active['version']}",
        )

        # Version history table
        if len(versions) > 1:
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown('<div class="ss-section-title">Version History</div>', unsafe_allow_html=True)
            for v in reversed(versions):
                is_active = v["version"] == active_v_num
                badge = "🟣" if is_active else "⚫"
                lineage = f"← v{v['parent_version']}" if v.get("parent_version") else "initial"
                fb_note = summarize_feedback(v.get("feedback_given")) if v.get("feedback_given") else ""
                label = f"{badge} **v{v['version']}** · {lineage}"
                if fb_note:
                    label += f" · _{fb_note[:50]}_"
                col_v, col_vdl = st.columns([3, 1])
                with col_v:
                    if st.button(label, key=f"hist_{v['version']}", use_container_width=True):
                        _restore_version(v)
                        st.rerun()
                with col_vdl:
                    st.download_button("⬇", data=v["data"], file_name=v["filename"],
                                       mime=v["mime"], key=f"hist_dl_{v['version']}")

            report_md = build_iteration_report(versions, preferred_version=active_v_num)
            st.download_button("⬇ Download iteration log", data=report_md,
                               file_name="scenesound_iteration_log.md", mime="text/markdown",
                               use_container_width=True)


# ═══════════════════════════════════════════
# COLUMN 3 — Conversational Refinement (only once audio exists)
# ═══════════════════════════════════════════
if has_audio:
    with col_refine:
        st.markdown('<div class="ss-section-title">Refine with AI</div>', unsafe_allow_html=True)
        st.markdown('<div class="ss-muted" style="margin-bottom:12px;">Tell SceneSound what to change in plain English.</div>', unsafe_allow_html=True)

        chat_history: list[dict] = st.session_state.setdefault("chat_history", [])
        cumulative_prefs: dict = st.session_state.setdefault("cumulative_prefs", {})

        # Chat history display
        chat_container = st.container()
        with chat_container:
            for msg in chat_history[-8:]:  # show last 8 messages
                st.markdown(
                    _render_chat_bubble_html(
                        msg.get("role", "assistant"),
                        msg.get("content", ""),
                        meta_note=msg.get("meta_note", ""),
                        meta_title=msg.get("meta_title", ""),
                    ),
                    unsafe_allow_html=True,
                )

        # Quick suggestions (2 columns so full labels remain visible without truncation)
        st.markdown('<div class="ss-muted" style="margin-top:8px;margin-bottom:6px;">Quick suggestions:</div>', unsafe_allow_html=True)
        quick_cols = st.columns(2)
        for i, suggestion in enumerate(QUICK_SUGGESTIONS):
            with quick_cols[i % 2]:
                if st.button(suggestion, key=f"qs_{i}", use_container_width=True):
                    st.session_state["refinement_instruction"] = suggestion
                    st.rerun()

        # Instruction input
        if "refinement_instruction" not in st.session_state:
            st.session_state["refinement_instruction"] = ""
        instruction = st.text_area(
            "Your instruction",
            height=80,
            placeholder='e.g. "Make the rain softer and add distant thunder"',
            label_visibility="collapsed",
            key="refinement_instruction",
        )

        pending_job = "stable_audio_job_id" in st.session_state
        active_v_num = st.session_state.get("active_version", versions[-1]["version"] if versions else 1)
        active_for_refine = {v["version"]: v for v in versions}.get(active_v_num, versions[-1])

        col_interpret, col_gen_refine = st.columns(2)
        with col_interpret:
            if st.button("🔍 Interpret changes", key="interpret_btn", use_container_width=True,
                         disabled=not instruction.strip()):
                try:
                    llm_allowed = False
                    gemini_key = ""
                    llm_gate_reason = None
                    if mode == MODE_LIVE:
                        gemini_key = get_config_value("GEMINI_API_KEY")
                        llm_allowed, llm_gate_reason = reserve_llm_access(
                            live_enabled=_live_enabled(),
                            has_api_key=bool(gemini_key),
                            invite_passcode=_invite_code(),
                            entered_passcode=st.session_state.get("entered_passcode", ""),
                            session_count=st.session_state.get("session_llm_count", 0),
                        )
                        if llm_allowed:
                            st.session_state["session_llm_count"] = st.session_state.get("session_llm_count", 0) + 1

                    result = interpret_conversational_feedback(
                        message=instruction,
                        current_prompt=active_for_refine["prompt"],
                        prior_preferences=cumulative_prefs or None,
                        target_duration=duration,
                        llm_enabled=llm_allowed,
                        llm_api_key=gemini_key if llm_allowed else None,
                    )
                    if mode == MODE_LIVE and llm_gate_reason and not llm_allowed and not result.get("fallback_reason"):
                        result["fallback_reason"] = llm_gate_reason
                    st.session_state["pending_refinement"] = result
                    st.session_state["revised_prompt_edit"] = result["revised_prompt"]
                    st.session_state["cumulative_prefs"] = result["merged_preferences"]
                    chat_history.append({"role": "user", "content": instruction})
                    fallback = result.get("fallback_reason") or ""
                    interp_mode = result.get("interpreter_mode", "rule_based")
                    if interp_mode == "llm":
                        meta_note = "Gemini LLM"
                        meta_title = "Interpreted with Gemini LLM"
                    elif fallback:
                        meta_note = "Rule-based · fallback"
                        meta_title = fallback
                    else:
                        meta_note = "Rule-based"
                        meta_title = "Interpreted offline with rule-based NLP"
                    chat_history.append({
                        "role": "assistant",
                        "content": result["assistant_summary"],
                        "meta_note": meta_note,
                        "meta_title": meta_title,
                    })
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

        with col_gen_refine:
            pending_ref = st.session_state.get("pending_refinement")
            if st.button("🎵 Generate refined", key="gen_refine_btn",
                         disabled=not pending_ref or pending_job,
                         type="primary", use_container_width=True):
                ref = pending_ref
                parent_v = active_for_refine["version"]
                if _submit_generation(
                    mode=mode,
                    prompt=ref["revised_prompt"],
                    duration=duration,
                    scene=scene,
                    mood=mood,
                    audio_type=audio_type,
                    signature=signature,
                    parent_version=parent_v,
                    feedback_from_parent=ref["structured_feedback"],
                    preferences_snapshot=ref["merged_preferences"],
                    clear_draft=True,
                ):
                    st.rerun()

        # Pending refinement preview
        if st.session_state.get("pending_refinement"):
            ref = st.session_state["pending_refinement"]
            with st.expander("Review revised prompt", expanded=False):
                if "revised_prompt_edit" not in st.session_state:
                    st.session_state["revised_prompt_edit"] = ref["revised_prompt"]
                edited = st.text_area(
                    "Revised prompt (editable)",
                    height=160,
                    label_visibility="collapsed",
                    key="revised_prompt_edit",
                )
                ref["revised_prompt"] = edited
                st.caption(f"Interpreter: {ref.get('interpreter_mode', 'rule_based')}")

        _poll_live_job(signature)

        # ── Structured feedback (secondary / collapsible) ──
        st.markdown("<br>", unsafe_allow_html=True)
        with st.expander("🎛️ Structured feedback controls", expanded=False):
            st.markdown('<div class="ss-muted" style="margin-bottom:8px;">Rate and tune your latest audio version.</div>', unsafe_allow_html=True)
            rating = st.select_slider(
                "How well does this match your scene?",
                options=[1, 2, 3, 4, 5],
                value=3,
                format_func=lambda x: RATING_LABELS[x],
                key=f"rating_v{active_for_refine['version']}",
            )
            c_i, c_p, c_t = st.columns(3)
            with c_i:
                intensity = st.selectbox("Intensity", INTENSITY_OPTIONS, key=f"int_v{active_for_refine['version']}")
            with c_p:
                pacing = st.selectbox("Pacing", PACING_OPTIONS, key=f"pac_v{active_for_refine['version']}")
            with c_t:
                tone = st.selectbox("Tone", TONE_OPTIONS, key=f"tone_v{active_for_refine['version']}")
            tags = st.multiselect("Sound adjustments", REFINEMENT_TAGS, key=f"tags_v{active_for_refine['version']}")
            keep_note = st.text_input("What worked? (preserve this)", placeholder="e.g. the steady rain texture", key=f"keep_v{active_for_refine['version']}")
            change_note = st.text_area("What should change?", height=68, placeholder="e.g. Make footsteps sharper", key=f"chg_v{active_for_refine['version']}")
            exclude_note = st.text_input("Avoid / remove", placeholder="e.g. No sirens", key=f"excl_v{active_for_refine['version']}")

            struct_fb = {
                "rating": rating, "intensity": intensity, "pacing": pacing,
                "tone": tone, "tags": tags, "keep": keep_note,
                "change": change_note, "exclude": exclude_note,
            }
            col_sa, col_sb = st.columns(2)
            with col_sa:
                if st.button("Apply structured feedback", key="apply_struct", use_container_width=True):
                    if not has_actionable_feedback(struct_fb):
                        st.error("Select at least one adjustment or enter a note.")
                    else:
                        try:
                            revised = build_revised_prompt(
                                active_for_refine["prompt"], struct_fb,
                                target_duration=duration,
                                prior_preferences=cumulative_prefs or None,
                            )
                            merged = merge_preferences(cumulative_prefs or None, struct_fb)
                            fb_norm = normalize_feedback(struct_fb)
                            summary = summarize_feedback(fb_norm)
                            st.session_state["pending_refinement"] = {
                                "structured_feedback": fb_norm,
                                "merged_preferences": merged,
                                "revised_prompt": revised,
                                "assistant_summary": summary,
                                "interpreter_mode": "structured_form",
                            }
                            st.session_state["revised_prompt_edit"] = revised
                            st.session_state["cumulative_prefs"] = merged
                            active_for_refine["feedback_given"] = fb_norm
                            chat_history.append({"role": "user", "content": f"Structured feedback: {summary}"})
                            chat_history.append({
                                "role": "assistant",
                                "content": f"Revised prompt drafted from your feedback. {summary}",
                                "meta_note": "Structured form",
                                "meta_title": "Applied from structured feedback controls",
                            })
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))
            with col_sb:
                if st.button("Save rating only", key="save_rating", use_container_width=True):
                    active_for_refine["feedback_given"] = normalize_feedback(struct_fb)
                    st.success(f"Rating saved: {rating}/5")

# ══════════════════════════════════════════════════════════════════════════════
# FOOTER
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown("""
<div style="border-top:1px solid rgba(255,255,255,.07);padding-top:20px;text-align:center;">
  <div style="font-size:14px;font-weight:700;color:#FFFFFF;margin-bottom:4px;">
    Scene<span style="color:#A78BFA;">Sound</span>
  </div>
  <div style="font-size:11px;color:#6B7280;">
    Prototype 2 · TAC 459 Generative AI and NLP ·
    Powered by <a href="https://stability.ai" style="color:#A78BFA;text-decoration:none;">Stability AI</a> · Stable Audio 3.0 ·
    TF-IDF retrieval + cosine similarity · Not an official Stability AI product
  </div>
</div>
""", unsafe_allow_html=True)
