"""Shared branding and presentation components for the SceneSound studio."""
from pathlib import Path
from html import escape
import base64
import mimetypes

import streamlit as st


def load_styles(root):
    """Embed local tokens before the layout so first paint needs no CSS fetch."""
    fonts = "@import url('https://fonts.googleapis.com/css2?family=Michroma&family=Manrope:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@400;500&display=swap');"
    tokens = (root / "static/tokens.css").read_text(encoding="utf-8")
    layout = (root / "ui/studio.css").read_text(encoding="utf-8")
    st.html(f"<style>{fonts}\n{tokens}\n{layout}</style>")


def asset_uri(name):
    """Small feature illustrations stay valid under hosted URL prefixes."""
    asset = Path(__file__).resolve().parent.parent / "static" / name
    mime = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(asset.read_bytes()).decode("ascii")


def metal_wordmark():
    renderer = (Path(__file__).parent / "metal-wordmark.js").read_text()
    return f'''<div class="wordmark-host"><canvas role="img" aria-label="SceneSound"></canvas><div class="metal-wordmark" aria-hidden="true">SceneSound</div></div><script>{renderer}</script>'''



def button(label, target, secondary=False):
    style = "secondary" if secondary else "primary"
    return f'<a class="button {style}" href="#{target}">{escape(label)}</a>'


def section_header(kicker, title, lead):
    return f'<div class="section-header"><span class="label">{kicker}</span><h2>{title}</h2><p class="lead">{lead}</p></div>'


def intro(*, paged=False):
    if paged:
        st.html('''<header class="site-header studio-brand"><nav aria-label="SceneSound brand">
          <span class="logo"><i aria-hidden="true"></i>SceneSound</span>
          <span class="studio-brand-note">Your scene. Your soundtrack.</span>
        </nav></header>''')
        return
    links = '<a href="#scene-direction">Scene</a><a href="#sound-prompt-editor">Prompt</a><a href="#soundtrack">Generate</a><a href="#edit-soundtrack">Edit</a><a href="#compare">Compare</a><a href="#example">Example</a>'
    st.html(f'''<header class="site-header"><nav aria-label="Main navigation">
      <a class="logo" href="#scene-direction"><i aria-hidden="true"></i>SceneSound</a>
      <div class="nav-links">{links}</div>{button("Start creating", "scene-direction")}
      <details class="mobile-menu"><summary>Menu</summary><div>{links}</div></details>
    </nav></header>''')


def hero(*, paged=False):
    steps = (['Describe', 'Review &amp; generate', 'Preview &amp; export'] if paged else
             ['Describe', 'Review prompt', 'Generate', 'Edit', 'Compare &amp; choose'])
    workflow = ''.join(f'<li><span>{i}</span>{label}</li>' for i, label in enumerate(steps, 1))
    st.html(f'''<section class="hero"><h1 class="visually-hidden">SceneSound</h1>{metal_wordmark()}
      <div class="hero-copy"><p class="tagline">Describe your scene. Create its soundtrack.</p>
      <ol class="workflow" aria-label="How to use SceneSound">
        {workflow}
      </ol></div>
    </section>''', unsafe_allow_javascript=True)


def about():
    st.html('''<section class="about-section" id="about"><h2>About SceneSound</h2>
      <p>SceneSound is a TAC 459 student project that helps creators make audio for short scenes.
      Describe your scene, choose a mood, and edit the prompt before generating a soundtrack
      to play, download, or preview with your footage.</p>
      <p><a href="https://stability.ai/" target="_blank" rel="noopener noreferrer">Stability AI</a>
      develops generative AI models for creative work. SceneSound uses its Stable Audio API
      to turn your reviewed text prompt into audio.</p>
    </section>''')


def features():
    wave = asset_uri("feature-wave.png")
    film = asset_uri("feature-filmstrip.jpg")
    st.html(f'''<section id="features"><h2>Features</h2><div class="features">
    <article class="feature-card"><div class="feature-visual prompt-art" aria-hidden="true"><span>SCENE</span><strong>Rain on pavement</strong><small>Ambience · Tense</small></div>
    <h3>Shape the prompt</h3><p>Describe your scene, select references, and edit the sound direction.</p></article>
    <article class="feature-card"><div class="feature-visual wave-art"><img src="{wave}" alt="Waveform of the sample soundtrack"></div>
    <h3>Generate audio</h3><p>Turn the reviewed prompt into a soundtrack you can play and download.</p></article>
    <article class="feature-card"><div class="feature-visual film-art"><img src="{film}" alt="Three frames from the demo clip"></div>
    <h3>Preview your scene</h3><p>Combine your soundtrack with uploaded footage or the example video, then download the MP4.</p></article>
    </div></section>''')


def example_demo(root):
    with st.container(key="example_panel"):
        st.html('<h2 id="example">Example</h2>')
        st.caption("Demo — no API call. Two prerecorded sound directions for the same scene. Open Compare & export and choose Try comparison demo to switch between them.")
        picture, sound = st.columns(2)
        with picture:
            st.subheader("Prototype 3 sample scene")
            example_video = root / 'examples/demo_class.mp4'
            if example_video.is_file():
                st.video(str(example_video))
            else:
                st.info('Add examples/demo_class.mp4 to make the class demo video available.')
            st.caption("Use this scene to compare two saved soundtrack directions.")
        with sound:
            st.subheader("Two sound directions")
            st.image(str(root / "static/comparison-scene.jpg"), caption="Frame from the bundled Prototype 3 demo")
            from audio_playback import play_audio
            play_audio({'data': (root / 'examples/demo_audio_A.m4a').read_bytes(), 'name': 'Demo direction A'})
            st.caption("Direction A · prerecorded demo audio")
            play_audio({'data': (root / 'examples/demo_audio_B.m4a').read_bytes(), 'name': 'Demo direction B'})
            st.caption("Direction B · prerecorded demo audio")
    st.html(f'<script>{(Path(__file__).parent / "player.js").read_text()}</script>',
            unsafe_allow_javascript=True)


def closing(*, paged=False):
    if paged:
        st.html('<footer><span>SceneSound</span><span>TAC 459 · Sound studio</span></footer>')
    else:
        st.html('<footer><span>SceneSound</span><a href="#scene-direction">Back to studio</a></footer>')
