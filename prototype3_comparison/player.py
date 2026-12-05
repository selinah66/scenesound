"""One movie player with A/B soundtrack switching at the same scene position."""
from __future__ import annotations

import base64
from html import escape
import json
from pathlib import Path


def player_html(previews: dict[str, bytes], labels: dict[str, str]) -> str:
    if not previews:
        raise ValueError("At least one completed preview is needed.")
    tracks = {label: {"label": labels[label], "src": "data:video/mp4;base64," + base64.b64encode(data).decode("ascii")}
              for label, data in previews.items() if data}
    if not tracks:
        raise ValueError("At least one completed preview is needed.")
    buttons = "".join(f'<button type="button" data-version="{label}" aria-pressed="false" '
                      f'{"" if label in tracks else "disabled"}>Play with {label}</button>' for label in ("A", "B"))
    payload = json.dumps(tracks, ensure_ascii=True).replace("<", "\\u003c")
    script = (Path(__file__).parent / "assets/comparison-player.js").read_text(encoding="utf-8")
    initial = escape(next(iter(tracks.values()))["label"])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
*{{box-sizing:border-box}}body{{margin:0;padding:4px;color:#0f1222;background:#fff;font:15px/1.5 Manrope,system-ui,sans-serif}}
.player{{max-width:960px;margin:auto}}video{{display:block;width:100%;height:clamp(190px,40vw,340px);object-fit:contain;background:#0f1222;border-radius:16px}}
.controls{{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:16px}}
button{{min-height:44px;border-radius:24px;padding:10px 24px;border:1px solid #838aa1;background:white;color:#0f1222;font:600 14px/1.2 system-ui,sans-serif;cursor:pointer}}
button[aria-pressed=true]{{background:#0f1222;border-color:#0f1222;color:white}}button:disabled{{opacity:.45;cursor:default}}
button:focus-visible{{outline:3px solid #4563f2;outline-offset:3px}}#active-label{{font-weight:600;margin:12px 0 0}}#player-note{{color:#5b6075;font-size:13px;margin:6px 0}}
</style></head><body><div class="player">
<video id="comparison-film" controls playsinline preload="metadata" aria-label="Scene with the current soundtrack"></video>
<div class="controls" role="group" aria-label="Choose a soundtrack">{buttons}</div>
<p id="active-label" aria-live="polite">{initial}</p>
<p id="player-note" aria-live="polite">Switch A/B to hear the same moment with a different soundtrack. Use the timeline to revisit a scene.</p>
</div><script id="comparison-tracks" type="application/json">{payload}</script><script>{script}</script></body></html>'''


def render_player(previews: dict[str, bytes], labels: dict[str, str]) -> None:
    import streamlit as st
    markup = player_html(previews, labels)
    if hasattr(st, "iframe"):
        st.iframe(markup, height="content", alt="Movie scene with A/B soundtrack controls")
    else:
        import streamlit.components.v1 as components
        components.html(markup, height=500, scrolling=True)
