"""Presentation components for the single-page SceneSound workspace."""
from pathlib import Path
from html import escape

import streamlit as st


def metal_wordmark():
    renderer = (Path(__file__).parent / "metal-wordmark.js").read_text()
    return f'''<h1 class="visually-hidden">SceneSound</h1><div class="wordmark-host"><canvas role="img" aria-label="SceneSound"></canvas><div class="metal-wordmark" aria-hidden="true">SceneSound</div></div><script>{renderer}</script>'''



def button(label, target, secondary=False):
    style = "secondary" if secondary else "primary"
    return f'<a class="button {style}" href="#{target}">{escape(label)}</a>'


def section_header(kicker, title, lead):
    return f'<div class="section-header"><span class="label">{kicker}</span><h2>{title}</h2><p class="lead">{lead}</p></div>'


def intro():
    links = '<a href="#home" aria-current="page">Home</a><a href="#features">Features</a><a href="#in-use">In use</a>'
    st.html(f'''<header class="site-header"><nav aria-label="Main navigation">
      <a class="logo" href="#home"><i aria-hidden="true"></i>SceneSound</a>
      <div class="nav-links">{links}</div>{button("Sound studio", "studio")}
      <details class="mobile-menu"><summary>Menu</summary><div>{links}</div></details>
    </nav></header>''')
    st.html(f'''<section class="hero" id="home">{metal_wordmark()}
      <div class="hero-copy"><span class="tag">Film audio workspace</span>
      <h2 class="tagline">Sound studio</h2>
      <p class="lead">Draft scene-based audio prompts, then generate and download soundtracks using Stable Audio.</p>
      <div class="actions">{button("Scene direction","studio")}{button("Soundtrack","soundtrack",True)}</div></div></section>''', unsafe_allow_javascript=True)
    cards = [("Scene direction","Describe the setting and sounds you want."),
             ("Build editable prompt","Review and edit your prompt before submitting."),
             ("Picture monitor","Upload an MP4 to preview it with this soundtrack.")]
    contents = "".join(f'<article class="feature-card"><span class="chip" aria-hidden="true"></span><h3>{title}</h3><p>{body}</p></article>' for title, body in cards)
    st.html(f'<section id="features">{section_header("Features","SceneSound workspace","[Placeholder: feature introduction]")}<div class="features">{contents}</div></section>')


def sample_player(audio_source):
    st.html(f'''<section class="in-use" id="in-use">
    {section_header("In use","Soundtrack","[Placeholder: soundtrack introduction]")}
    <article class="player"><div class="cover" aria-hidden="true"></div>
    <h3>Sample track</h3><p>test_audio.mp3</p>
    <audio preload="metadata" src="{audio_source}"></audio>
    <input class="seek" type="range" min="0" max="100" value="0" aria-label="Sample playback position">
    <div class="times"><span>0:00</span><span>–:––</span></div>
    <div class="transport"><button disabled aria-label="Previous track">‹</button>
    <button class="play primary" aria-label="Play sample">▶</button>
    <button disabled aria-label="Next track">›</button></div></article></section>
    <script>{(Path(__file__).parent / "player.js").read_text()}</script>''', unsafe_allow_javascript=True)


def closing():
    st.html(f'''<section class="cta"><h2>Sound studio</h2><p>Describe the setting and sounds you want.</p>{button("Scene direction","studio")}</section>
    <footer><span>SceneSound</span><a href="#home">Back to top</a></footer>''')
