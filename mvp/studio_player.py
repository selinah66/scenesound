"""Custom HTML5/Web Audio waveform player and synced video preview component."""

from __future__ import annotations

import base64
import html

import streamlit as st
import streamlit.components.v1 as components


def build_studio_player_html(
    *,
    audio_bytes: bytes,
    version: int,
    source_label: str,
    video_bytes: bytes | None = None,
    video_mime: str = "video/mp4",
    player_id: str = "studio",
) -> tuple[str, int]:
    """Build standalone HTML/JS for a real-waveform audio player with optional video sync."""
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
    has_video = bool(video_bytes)
    video_b64 = base64.b64encode(video_bytes).decode("ascii") if video_bytes else ""
    safe_source = html.escape(source_label)
    safe_video_mime = html.escape(video_mime)
    safe_id = html.escape(player_id)

    video_markup = (
        f"""
        <div class="video-stage">
          <video id="vid-{safe_id}" playsinline preload="metadata" muted></video>
          <div class="sync-badge-row">
            <span class="sync-badge">Browser preview sync &middot; Not frame-accurate muxed export</span>
            <label class="mute-toggle">
              <input type="checkbox" id="mute-orig-{safe_id}" checked />
              <span>Mute original clip audio</span>
            </label>
          </div>
        </div>
        """
        if has_video
        else ""
    )

    markup = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 0;
    background: transparent;
    color: #F3F4F6;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    overflow-x: hidden;
  }}
  .studio-card {{
    background: linear-gradient(165deg, #181A27 0%, #10121A 100%);
    border: 1px solid rgba(167, 139, 250, 0.24);
    border-top: 2px solid rgba(139, 92, 246, 0.6);
    border-radius: 14px;
    padding: 15px 16px;
    max-width: 100%;
    overflow: hidden;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
  }}
  .top-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
    flex-wrap: wrap;
  }}
  .version-pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 600;
    color: #F5F3FF;
    background: rgba(139, 92, 246, 0.22);
    border: 1px solid rgba(167, 139, 250, 0.4);
    border-radius: 999px;
    padding: 3px 10px;
  }}
  .version-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #A78BFA;
    box-shadow: 0 0 8px rgba(167, 139, 250, 0.9);
  }}
  .source-tag {{
    font-size: 11px;
    color: #9CA3AF;
  }}
  .video-stage {{
    margin-bottom: 12px;
  }}
  .video-stage video {{
    width: 100%;
    max-height: 230px;
    border-radius: 10px;
    background: #07080C;
    display: block;
    object-fit: contain;
  }}
  .sync-badge-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 6px;
  }}
  .sync-badge {{
    font-size: 11px;
    color: #A78BFA;
  }}
  .mute-toggle {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: #D1D5DB;
    cursor: pointer;
  }}
  .mute-toggle input {{
    accent-color: #8B5CF6;
  }}
  .wave-wrap {{
    position: relative;
    background: #0B0C11;
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 10px;
    padding: 8px 10px;
    margin-bottom: 10px;
  }}
  canvas {{
    width: 100%;
    height: 68px;
    display: block;
    cursor: pointer;
  }}
  .controls {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }}
  .left-controls {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .play-btn {{
    width: 36px;
    height: 36px;
    border-radius: 999px;
    border: none;
    background: linear-gradient(135deg, #8B5CF6, #6D28D9);
    color: #FFFFFF;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    box-shadow: 0 4px 14px rgba(139, 92, 246, 0.35);
    transition: transform 0.12s ease;
  }}
  .play-btn:hover {{ transform: scale(1.04); }}
  .restart-btn {{
    background: rgba(255, 255, 255, 0.06);
    color: #D1D5DB;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    cursor: pointer;
  }}
  .restart-btn:hover {{ background: rgba(255, 255, 255, 0.11); }}
  .time-readout {{
    font-variant-numeric: tabular-nums;
    font-size: 12px;
    color: #D1D5DB;
  }}
  .vol-group {{
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    color: #9CA3AF;
  }}
  .vol-group input[type="range"] {{
    width: 88px;
    accent-color: #8B5CF6;
    cursor: pointer;
  }}
  @media (max-width: 480px) {{
    .studio-card {{ padding: 12px; }}
    .vol-group input[type="range"] {{ width: 72px; }}
    .restart-btn {{ padding: 6px 8px; }}
  }}
</style>
</head>
<body>
  <div class="studio-card">
    <div class="top-row">
      <span class="version-pill"><span class="version-dot"></span>Version {version}</span>
      <span class="source-tag">{safe_source}</span>
    </div>
    {video_markup}
    <div class="wave-wrap">
      <canvas id="wave-{safe_id}"></canvas>
    </div>
    <div class="controls">
      <div class="left-controls">
        <button class="play-btn" id="play-{safe_id}" aria-label="Play or pause">
          <svg id="icon-play-{safe_id}" width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
            <path d="M8 5v14l11-7z"/>
          </svg>
        </button>
        <button class="restart-btn" id="restart-{safe_id}">Restart</button>
        <span class="time-readout" id="time-{safe_id}">0:00 / 0:00</span>
      </div>
      <div class="vol-group">
        <span>Vol</span>
        <input type="range" id="vol-{safe_id}" min="0" max="1" step="0.02" value="0.9" />
      </div>
    </div>
    <audio id="aud-{safe_id}" preload="auto"></audio>
  </div>

<script>
(function() {{
  const id = "{safe_id}";
  const audioB64 = "{audio_b64}";
  const videoB64 = "{video_b64}";
  const hasVideo = {str(has_video).lower()};

  const audioEl = document.getElementById("aud-" + id);
  const videoEl = hasVideo ? document.getElementById("vid-" + id) : null;
  const muteOrigEl = hasVideo ? document.getElementById("mute-orig-" + id) : null;
  const playBtn = document.getElementById("play-" + id);
  const restartBtn = document.getElementById("restart-" + id);
  const iconEl = document.getElementById("icon-play-" + id);
  const timeEl = document.getElementById("time-" + id);
  const volEl = document.getElementById("vol-" + id);
  const canvas = document.getElementById("wave-" + id);
  const ctx = canvas.getContext("2d");

  function b64ToBytes(b64) {{
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }}

  const audioBytes = b64ToBytes(audioB64);
  const audioBlob = new Blob([audioBytes], {{ type: "audio/mpeg" }});
  const audioUrl = URL.createObjectURL(audioBlob);
  audioEl.src = audioUrl;
  audioEl.volume = parseFloat(volEl.value);

  if (videoEl && videoB64) {{
    const vidBytes = b64ToBytes(videoB64);
    const vidBlob = new Blob([vidBytes], {{ type: "{safe_video_mime}" }});
    videoEl.src = URL.createObjectURL(vidBlob);
    videoEl.muted = muteOrigEl ? muteOrigEl.checked : true;
  }}

  let peaks = new Array(72).fill(0.18);
  let decodedDuration = 0;

  async function decodeWaveform() {{
    try {{
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ac = new AudioCtx();
      const buffer = await ac.decodeAudioData(audioBytes.buffer.slice(0));
      decodedDuration = buffer.duration || 0;
      const channel = buffer.getChannelData(0);
      const bars = 72;
      const step = Math.max(1, Math.floor(channel.length / bars));
      const raw = [];
      let maxVal = 0.001;
      for (let i = 0; i < bars; i++) {{
        const start = i * step;
        const end = Math.min(channel.length, start + step);
        let peak = 0;
        for (let j = start; j < end; j++) {{
          const v = Math.abs(channel[j]);
          if (v > peak) peak = v;
        }}
        raw.push(peak);
        if (peak > maxVal) maxVal = peak;
      }}
      peaks = raw.map(v => Math.max(0.08, v / maxVal));
      ac.close();
      drawWaveform();
      updateTime();
    }} catch (err) {{
      drawWaveform();
    }}
  }}

  function fmt(sec) {{
    if (!isFinite(sec) || sec < 0) sec = 0;
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return m + ":" + String(s).padStart(2, "0");
  }}

  function getDuration() {{
    return (isFinite(audioEl.duration) && audioEl.duration > 0)
      ? audioEl.duration
      : decodedDuration;
  }}

  function drawWaveform() {{
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const w = rect.width;
    const h = rect.height;
    ctx.clearRect(0, 0, w, h);

    const dur = getDuration();
    const progress = dur > 0 ? Math.min(1, audioEl.currentTime / dur) : 0;
    const count = peaks.length;
    const gap = 3;
    const barW = Math.max(2, (w - gap * (count - 1)) / count);

    const barGrad = ctx.createLinearGradient(0, 0, 0, h);
    barGrad.addColorStop(0, "#C4B5FD");
    barGrad.addColorStop(1, "#7C3AED");

    for (let i = 0; i < count; i++) {{
      const ratio = i / count;
      const barH = Math.max(4, peaks[i] * (h - 10));
      const x = i * (barW + gap);
      const y = (h - barH) / 2;
      ctx.fillStyle = ratio <= progress ? barGrad : "rgba(167, 139, 250, 0.22)";
      ctx.beginPath();
      if (ctx.roundRect) {{
        ctx.roundRect(x, y, barW, barH, 2);
      }} else {{
        ctx.rect(x, y, barW, barH);
      }}
      ctx.fill();
    }}
  }}

  function updateTime() {{
    timeEl.textContent = fmt(audioEl.currentTime) + " / " + fmt(getDuration());
  }}

  function setPlayIcon(playing) {{
    iconEl.innerHTML = playing
      ? '<path d="M6 5h4v14H6zm8 0h4v14h-4z"/>'
      : '<path d="M8 5v14l11-7z"/>';
  }}

  function togglePlay() {{
    if (audioEl.paused) {{
      if (videoEl) {{
        videoEl.currentTime = Math.min(audioEl.currentTime, videoEl.duration || audioEl.currentTime);
        videoEl.play().catch(() => {{}});
      }}
      audioEl.play().then(() => setPlayIcon(true)).catch(() => {{}});
    }} else {{
      audioEl.pause();
      if (videoEl) videoEl.pause();
      setPlayIcon(false);
    }}
  }}

  playBtn.addEventListener("click", togglePlay);

  restartBtn.addEventListener("click", () => {{
    audioEl.currentTime = 0;
    if (videoEl) videoEl.currentTime = 0;
    drawWaveform();
    updateTime();
  }});

  volEl.addEventListener("input", () => {{
    audioEl.volume = parseFloat(volEl.value);
  }});

  if (muteOrigEl && videoEl) {{
    muteOrigEl.addEventListener("change", () => {{
      videoEl.muted = muteOrigEl.checked;
    }});
  }}

  canvas.addEventListener("click", (e) => {{
    const rect = canvas.getBoundingClientRect();
    const dur = getDuration();
    if (!rect.width || dur <= 0) return;
    const pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const target = pct * dur;
    audioEl.currentTime = target;
    if (videoEl) {{
      videoEl.currentTime = Math.min(target, videoEl.duration || target);
    }}
    drawWaveform();
    updateTime();
  }});

  audioEl.addEventListener("timeupdate", () => {{
    drawWaveform();
    updateTime();
  }});
  audioEl.addEventListener("loadedmetadata", () => {{
    updateTime();
    drawWaveform();
  }});
  audioEl.addEventListener("ended", () => {{
    setPlayIcon(false);
    if (videoEl) videoEl.pause();
    drawWaveform();
  }});

  window.addEventListener("resize", drawWaveform);
  decodeWaveform();
}})();
</script>
</body>
</html>"""

    height = 455 if has_video else 208
    return markup, height


def render_studio_player(
    *,
    audio_bytes: bytes,
    version: int,
    source_label: str,
    video_bytes: bytes | None = None,
    video_mime: str = "video/mp4",
    player_id: str = "studio",
) -> None:
    """Render the interactive audio waveform and optional synced video preview in Streamlit."""
    markup, height = build_studio_player_html(
        audio_bytes=audio_bytes,
        version=version,
        source_label=source_label,
        video_bytes=video_bytes,
        video_mime=video_mime,
        player_id=player_id,
    )
    if hasattr(st, "iframe"):
        st.iframe(markup, height=height)
    else:
        components.html(markup, height=height)
