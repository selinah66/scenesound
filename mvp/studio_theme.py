"""Cinematic hero slideshow and creative inspiration gallery using local licensed assets."""

from __future__ import annotations

import base64
import html
from pathlib import Path

import streamlit as st

ASSETS_SCENES_DIR = Path(__file__).resolve().parents[1] / "assets" / "scenes"

SCENE_SHOWCASE = [
    {
        "filename": "rainy_neon_city.jpg",
        "title": "Rainy Neon City",
        "mood": "Melancholic",
        "audio_type": "Ambience + Piano",
        "caption": "Rainy neon-lit city at night — melancholic piano & wet-pavement urban ambience",
        "reduced_note": "Rainy Neon City · Mountain Golden Hour · Misty Forest · Futuristic Skyline · Warm Evening",
    },
    {
        "filename": "mountain_golden_hour.jpg",
        "title": "Golden Hour Ridge",
        "mood": "Uplifting",
        "audio_type": "Instrumental music",
        "caption": "Mountain landscape at golden hour — uplifting cinematic strings & warm horizon swell",
    },
    {
        "filename": "misty_forest.jpg",
        "title": "Misty Forest",
        "mood": "Calm",
        "audio_type": "Ambience",
        "caption": "Misty evergreen forest — immersive wind through pines & distant woodland soundscape",
    },
    {
        "filename": "futuristic_city.jpg",
        "title": "Futuristic Skyline",
        "mood": "Urgent",
        "audio_type": "Sound design",
        "caption": "Neon futuristic cityscape — pulsing electronic textures & sci-fi sound design",
    },
    {
        "filename": "warm_film_scene.jpg",
        "title": "Warm Evening Scene",
        "mood": "Intimate",
        "audio_type": "Instrumental music",
        "caption": "Intimate warm-toned evening scene — soft acoustic chords & emotional score",
    },
]


@st.cache_data(show_spinner=False)
def load_scene_image_data_uri(filename: str) -> str:
    """Read a local scene image from assets/scenes and return a base64 data URI."""
    path = ASSETS_SCENES_DIR / filename
    if not path.is_file():
        return ""
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def build_hero_html() -> str:
    """Build the cinematic crossfade hero HTML/CSS with dark overlays and grid framing."""
    slide_divs: list[str] = []
    caption_divs: list[str] = []
    total = len(SCENE_SHOWCASE)
    cycle_sec = total * 7  # 7s per scene -> 35s smooth loop

    for idx, scene in enumerate(SCENE_SHOWCASE):
        uri = load_scene_image_data_uri(scene["filename"])
        delay = idx * 7
        safe_caption = html.escape(scene["caption"])
        safe_mood = html.escape(scene["mood"])
        safe_type = html.escape(scene["audio_type"])
        bg_style = (
            f"background-image: url('{uri}');"
            if uri
            else "background: linear-gradient(135deg, #1E1B3A, #12141F);"
        )
        slide_divs.append(
            f'<div class="ss-hero-slide ss-slide-{idx}" '
            f'style="{bg_style} animation-delay: {delay}s;"></div>'
        )
        caption_divs.append(
            f'<div class="ss-hero-caption ss-cap-{idx}" style="animation-delay: {delay}s;">'
            f'<span class="ss-cap-tag">{safe_mood} · {safe_type}</span>'
            f'<span class="ss-cap-text">{safe_caption}</span>'
            f"</div>"
        )

    slides_html = "\n".join(slide_divs)
    captions_html = "\n".join(caption_divs)

    return f"""
<style>
.ss-hero-stage {{
  position: relative;
  border-radius: 18px;
  overflow: hidden;
  min-height: 360px;
  border: 1px solid rgba(167, 139, 250, 0.24);
  box-shadow: 0 22px 54px rgba(0, 0, 0, 0.48);
  margin-bottom: 22px;
  background: #0D0F18;
}}
.ss-hero-slide {{
  position: absolute;
  inset: 0;
  background-size: cover;
  background-position: center;
  opacity: 0;
  transform: scale(1.03);
  animation: ss-crossfade {cycle_sec}s ease-in-out infinite;
  will-change: opacity, transform;
}}
.ss-slide-0 {{ opacity: 1; }}
@keyframes ss-crossfade {{
  0%   {{ opacity: 0; transform: scale(1.04); }}
  5%   {{ opacity: 1; transform: scale(1.02); }}
  20%  {{ opacity: 1; transform: scale(1.0); }}
  26%  {{ opacity: 0; transform: scale(1.0); }}
  100% {{ opacity: 0; }}
}}
.ss-hero-overlay {{
  position: absolute;
  inset: 0;
  background:
    linear-gradient(100deg, rgba(10, 11, 18, 0.93) 0%, rgba(12, 14, 24, 0.78) 46%, rgba(12, 14, 24, 0.36) 100%),
    linear-gradient(180deg, rgba(10, 11, 18, 0.25) 0%, rgba(10, 11, 18, 0.86) 100%);
  z-index: 2;
}}
.ss-hero-grid {{
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(196, 181, 253, 0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(196, 181, 253, 0.055) 1px, transparent 1px);
  background-size: 42px 42px;
  mask-image: radial-gradient(ellipse 85% 85% at 65% 45%, #000 35%, transparent 100%);
  z-index: 3;
  pointer-events: none;
}}
.ss-hero-content {{
  position: relative;
  z-index: 4;
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(260px, 0.85fr);
  gap: 28px;
  align-items: center;
  padding: 34px 36px 56px;
}}
.ss-hero-kicker {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: #DDD6FE;
  background: rgba(139, 92, 246, 0.2);
  border: 1px solid rgba(167, 139, 250, 0.38);
  border-radius: 999px;
  padding: 4px 12px;
  margin-bottom: 14px;
}}
.ss-hero-headline {{
  font-size: 48px;
  font-weight: 800;
  color: #FFFFFF;
  letter-spacing: -0.03em;
  line-height: 1.06;
  margin: 0 0 12px;
}}
.ss-hero-headline span {{
  background: linear-gradient(135deg, #F5F3FF 0%, #C4B5FD 55%, #8B5CF6 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}}
.ss-hero-tagline {{
  font-size: 16px;
  font-weight: 600;
  color: #E5E7EB;
  margin-bottom: 6px;
  letter-spacing: -0.01em;
}}
.ss-hero-desc {{
  font-size: 14px;
  line-height: 1.6;
  color: #CBD5E1;
  max-width: 520px;
  margin: 0;
}}
.ss-hero-workflow {{
  background: rgba(16, 18, 29, 0.78);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(167, 139, 250, 0.26);
  border-top: 2px solid rgba(139, 92, 246, 0.7);
  border-radius: 14px;
  padding: 18px 20px 10px;
}}
.ss-hero-caption-bar {{
  position: absolute;
  left: 36px;
  right: 36px;
  bottom: 16px;
  z-index: 4;
  min-height: 24px;
}}
.ss-hero-caption {{
  position: absolute;
  left: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  opacity: 0;
  animation: ss-capfade {cycle_sec}s ease-in-out infinite;
}}
.ss-cap-0 {{ opacity: 1; }}
@keyframes ss-capfade {{
  0%   {{ opacity: 0; }}
  5%   {{ opacity: 1; }}
  20%  {{ opacity: 1; }}
  26%  {{ opacity: 0; }}
  100% {{ opacity: 0; }}
}}
.ss-cap-tag {{
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #EDE9FE;
  background: rgba(139, 92, 246, 0.28);
  border: 1px solid rgba(167, 139, 250, 0.42);
  border-radius: 999px;
  padding: 2px 9px;
}}
.ss-cap-text {{
  font-size: 12px;
  color: #D1D5DB;
}}
@media (max-width: 900px) {{
  .ss-hero-content {{
    grid-template-columns: 1fr;
    padding: 24px 20px 64px;
    gap: 18px;
  }}
  .ss-hero-headline {{ font-size: 32px; }}
  .ss-hero-caption-bar {{ left: 20px; right: 20px; bottom: 14px; }}
}}
@media (prefers-reduced-motion: reduce) {{
  .ss-hero-slide, .ss-hero-caption {{
    animation: none !important;
    transform: none !important;
  }}
  .ss-hero-slide {{ opacity: 0; }}
  .ss-slide-0 {{ opacity: 1; }}
  .ss-hero-caption {{ opacity: 0; }}
  .ss-cap-0 {{ opacity: 1; }}
}}
</style>

<div class="ss-hero-stage">
  {slides_html}
  <div class="ss-hero-overlay"></div>
  <div class="ss-hero-grid"></div>
  <div class="ss-hero-content">
    <div>
      <div class="ss-hero-kicker">AI Sound Design Studio · Filmmaker Edition</div>
      <h1 class="ss-hero-headline">Bring every scene<br><span>to life.</span></h1>
      <div class="ss-hero-tagline">Your vision. Your sound. Endless possibilities.</div>
      <p class="ss-hero-desc">
        Generate, refine, and personalize soundtracks for your scenes with AI.
        Describe the moment, shape the atmosphere, and iterate conversationally until it fits the cut.
      </p>
    </div>
    <div class="ss-hero-workflow">
      <div class="ss-section-title">Studio Workflow</div>
      <div class="ss-how-row"><div class="ss-step-num">1</div>
        <div class="ss-how-text"><strong>Upload &amp; Describe</strong>
          <p>Drop in a clip and describe the sonic mood.</p></div></div>
      <div class="ss-how-row"><div class="ss-step-num">2</div>
        <div class="ss-how-text"><strong>Retrieve &amp; Generate</strong>
          <p>Match TF-IDF sound references and generate audio.</p></div></div>
      <div class="ss-how-row"><div class="ss-step-num">3</div>
        <div class="ss-how-text"><strong>Refine Conversationally</strong>
          <p>Direct revisions in plain English across versions.</p></div></div>
    </div>
  </div>
  <div class="ss-hero-caption-bar">
    {captions_html}
  </div>
</div>
"""


def build_inspiration_gallery_html() -> str:
    """Build a compact visual inspiration gallery showing scene-to-sound pairings."""
    cards: list[str] = []
    for scene in SCENE_SHOWCASE:
        uri = load_scene_image_data_uri(scene["filename"])
        safe_title = html.escape(scene["title"])
        safe_mood = html.escape(scene["mood"])
        safe_type = html.escape(scene["audio_type"])
        safe_cap = html.escape(scene["caption"].split(" — ", 1)[-1])
        bg_style = (
            f"background-image: url('{uri}');"
            if uri
            else "background: linear-gradient(135deg, #1E1B3A, #12141F);"
        )
        cards.append(
            f'<div class="ss-insp-card">'
            f'  <div class="ss-insp-img" style="{bg_style}">'
            f'    <span class="ss-insp-badge">{safe_mood} · {safe_type}</span>'
            f"  </div>"
            f'  <div class="ss-insp-body">'
            f'    <div class="ss-insp-title">{safe_title}</div>'
            f'    <div class="ss-insp-sub">{safe_cap}</div>'
            f"  </div>"
            f"</div>"
        )

    cards_html = "\n".join(cards)
    return f"""
<style>
.ss-insp-panel {{
  background: linear-gradient(180deg, rgba(22, 25, 38, 0.92), rgba(14, 16, 25, 0.95));
  border: 1px solid rgba(167, 139, 250, 0.18);
  border-radius: 14px;
  padding: 16px 18px;
}}
.ss-insp-header {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}}
.ss-insp-note {{
  font-size: 11px;
  color: #9CA3AF;
}}
.ss-insp-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}}
.ss-insp-card {{
  background: #12141E;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  overflow: hidden;
}}
.ss-insp-card:last-child {{
  grid-column: span 2;
}}
.ss-insp-img {{
  position: relative;
  height: 92px;
  background-size: cover;
  background-position: center;
}}
.ss-insp-img::after {{
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, transparent 25%, rgba(10, 11, 18, 0.85) 100%);
}}
.ss-insp-badge {{
  position: absolute;
  left: 8px;
  bottom: 7px;
  z-index: 2;
  font-size: 10px;
  font-weight: 700;
  color: #EDE9FE;
  background: rgba(17, 19, 30, 0.78);
  border: 1px solid rgba(167, 139, 250, 0.35);
  border-radius: 999px;
  padding: 2px 8px;
}}
.ss-insp-body {{
  padding: 8px 10px 10px;
}}
.ss-insp-title {{
  font-size: 12px;
  font-weight: 700;
  color: #F3F4F6;
  margin-bottom: 2px;
}}
.ss-insp-sub {{
  font-size: 11px;
  line-height: 1.35;
  color: #9CA3AF;
}}
@media (max-width: 640px) {{
  .ss-insp-grid {{ grid-template-columns: 1fr; }}
  .ss-insp-card:last-child {{ grid-column: span 1; }}
}}
</style>
<div class="ss-insp-panel">
  <div class="ss-insp-header">
    <div class="ss-section-title" style="margin-bottom:0;">Creative Inspiration · Scene &amp; Sound Pairings</div>
    <div class="ss-insp-note">Visual moodboards only — not pre-generated audio previews</div>
  </div>
  <div class="ss-insp-grid">
    {cards_html}
  </div>
</div>
"""
