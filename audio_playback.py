"""Consistent high-contrast playback; the dark progress shows elapsed time only."""
import base64
from html import escape
from pathlib import Path

import streamlit as st
from media_audio import AudioError, cached_audio


def player_html(prepared, label='Soundtrack'):
    script = (Path(__file__).parent / 'audio_player_frontend/player.js').read_text(encoding='utf-8')
    encoded = base64.b64encode(prepared).decode('ascii')
    return '''<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{margin:0;font:14px system-ui,sans-serif;color:#101116;background:transparent}
.player{display:flex;align-items:center;gap:12px;border:2px solid #343640;border-radius:14px;padding:12px;background:#eceef2;min-height:76px}
button{cursor:pointer;border:1px solid #343640;border-radius:24px;background:#fff;color:#101116;min-height:44px;padding:8px 12px;font:inherit;flex-shrink:0}
#play{width:46px;background:#101116;color:#fff;font-size:20px}button:disabled{opacity:.55;cursor:wait}
button:focus-visible,input:focus-visible{outline:3px solid #4655df;outline-offset:3px}
.timeline{flex:1;min-width:40px}input{width:100%;margin:10px 0;cursor:pointer;touch-action:pan-y}
input[type=range]{appearance:none;-webkit-appearance:none;height:10px;border:1px solid #6a6e78;border-radius:8px;background:linear-gradient(to right,#101116 0%,#101116 var(--played,0%),#c3c8d2 var(--played,0%),#c3c8d2 100%)}
input::-webkit-slider-thumb{appearance:none;-webkit-appearance:none;width:19px;height:19px;background:#101116;border:2px solid #fff;border-radius:50%;box-shadow:0 0 0 1px #101116}
input::-moz-range-thumb{width:16px;height:16px;background:#101116;border:2px solid #fff;border-radius:50%;box-shadow:0 0 0 1px #101116}
.times{display:flex;justify-content:space-between;font-variant-numeric:tabular-nums;font-size:12px;font-weight:600}
#status{margin:4px 0 0;font-size:12px;color:#a12821;min-height:16px}
audio{display:none}@media(max-width:350px){.player{gap:8px;padding:8px}#mute{padding:6px;font-size:12px}}
</style></head><body><div class="player" role="group" aria-label="''' + escape(label, quote=True) + '''">
<audio id="audio" preload="metadata" playsinline src="data:audio/wav;base64,''' + encoded + '''"></audio>
<button type="button" id="play" aria-label="Play soundtrack" disabled>▶</button>
<div class="timeline"><input id="seek" type="range" min="0" max="1000" step="1" value="0" style="--played:0%" aria-label="Playback position" aria-valuetext="0:00" disabled>
<div class="times"><span id="elapsed">0:00</span><span id="duration">0:00</span></div></div>
<button type="button" id="mute" aria-pressed="false">Mute</button></div>
<p id="status" role="status" aria-live="polite"></p><script>''' + script + '</script></body></html>'


def play_audio(record):
    try:
        prepared = cached_audio(st.session_state, record['data'])
    except AudioError as error:
        st.error(str(error))
        return False
    from streamlit.components.v1 import html
    html(player_html(prepared, record.get('name') or record.get('version_name') or 'Soundtrack'), height=108)
    return True
