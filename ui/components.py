"""Presentation components for the single-page SceneSound workspace."""
from pathlib import Path
from html import escape

import streamlit as st


def metal_wordmark():
    renderer = (Path(__file__).parent / "metal-wordmark.js").read_text()
    return f'''<div class="wordmark-host"><canvas role="img" aria-label="SceneSound"></canvas><div class="metal-wordmark" aria-hidden="true">SceneSound</div></div><script>{renderer}</script>'''



def button(label, target, secondary=False):
    style = "secondary" if secondary else "primary"
    return f'<a class="button {style}" href="#{target}">{escape(label)}</a>'


def section_header(kicker, title, lead):
    return f'<div class="section-header"><span class="label">{kicker}</span><h2>{title}</h2><p class="lead">{lead}</p></div>'


def intro():
    links = '<a href="#features">Feature</a><a href="#example">Example</a><a href="#about">About</a>'
    st.html(f'''<header class="site-header"><nav aria-label="Main navigation">
      <a class="logo" href="#scene-direction"><i aria-hidden="true"></i>SceneSound</a>
      <div class="nav-links">{links}</div>{button("Start creating", "scene-direction")}
      <details class="mobile-menu"><summary>Menu</summary><div>{links}</div></details>
    </nav></header>''')


def about():
    tagline = "Draft scene-based audio prompts, then generate and download soundtracks using Stable Audio."
    words = []
    offset = 0
    for word in tagline.split():
        letters = "".join(
            f'<span class="type-character" style="--character:{offset + index}">{escape(letter)}</span>'
            for index, letter in enumerate(word)
        )
        words.append(f'<span class="type-word">{letters}</span>')
        offset += len(word) + 1
    typed_text = " ".join(words)
    st.html(f'''<section class="hero" id="about"><h1 class="visually-hidden">SceneSound</h1>{metal_wordmark()}
      <div class="hero-copy"><span class="voice-meter" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>
      <p class="lead rhythm"><span class="visually-hidden">{tagline}</span><span aria-hidden="true">{typed_text}</span></p></div>
    </section>''', unsafe_allow_javascript=True)


def features():
    st.html('''<section id="features"><h2>Features</h2><div class="features">
    <article class="feature-card"><div class="feature-visual prompt-art" aria-hidden="true"><span>SCENE</span><strong>Rain on pavement</strong><small>Ambience · Tense</small></div>
    <h3>Shape the prompt</h3><p>Describe your scene, select references, and edit the sound direction.</p></article>
    <article class="feature-card"><div class="feature-visual wave-art"><img src="app/static/feature-wave.png" alt="Waveform of the sample soundtrack"></div>
    <h3>Generate audio</h3><p>Turn the reviewed prompt into a soundtrack you can play and download.</p></article>
    <article class="feature-card"><div class="feature-visual film-art"><img src="app/static/feature-filmstrip.jpg" alt="Three frames from the demo clip"></div>
    <h3>Preview with footage</h3><p>Play your uploaded clip with the selected audio in one preview.</p></article>
    </div></section>''')


def sample_player(audio_source, scene_text, references, generated, *, mood, audio_type,
                  duration, has_draft, clip_url=None, clip_name=""):
    prompt_anchor = "sound-prompt-editor" if has_draft else "scene-direction"
    if references:
        reference = references[0]
        score = min(reference["score"], 1)
        match = f"""
          <div class="match-meter" aria-hidden="true"><span style="--match:{score:.4f}"></span></div>
          <p class="match-score">Similarity {reference['score']:.3f}</p>
          <p>{escape(reference["description"])}</p>"""
    else:
        match = '<p>No matching reference for this scene.</p>'

    source = "Generated soundtrack" if generated else "Sample soundtrack"
    output_status = "Generated from the reviewed prompt." if generated else "Bundled sample available."
    if clip_url:
        visual = f'''<figure class="cover example-footage">
          <video controls playsinline preload="metadata" aria-label="Uploaded scene" src="{escape(clip_url, quote=True)}"></video>
          <figcaption class="visually-hidden">{escape(clip_name)}</figcaption>
        </figure>'''
    else:
        waveform = "" if generated else '<img src="app/static/feature-wave.png" alt="">'
        visual = f'<div class="cover" aria-hidden="true">{waveform}</div>'

    st.html(f'''<section class="in-use" id="example">
      <div class="example-context">
        <h2>Example</h2>
        <div class="scene-input">
          <p class="label">Your scene prompt</p>
          <blockquote class="scene-quote" tabindex="0">{escape(scene_text) or "Enter a description in the studio."}</blockquote>
        </div>
        <div class="generation-process">
          <ol class="signal-path" aria-label="How SceneSound creates audio">
            <li class="stage">
              <div class="stage-card">
                <h3>Match</h3>
                <p>Closest text match.</p>
                {match}
              </div>
            </li>
            <li class="stage">
              <div class="stage-card">
                <h3>Compose</h3>
                <p>Assemble the editable sound prompt.</p>
                <p class="example-prompt">{escape(mood)} · {escape(audio_type)} · {duration}s</p>
                <a class="review-prompt-link" href="#{prompt_anchor}">Review in studio</a>
              </div>
            </li>
            <li class="stage">
              <div class="stage-card">
                <h3>Render</h3>
                <p>Send the reviewed prompt and duration to Stable Audio.</p>
                <p class="output-status">{output_status}</p>
              </div>
            </li>
          </ol>
        </div>
      </div>
      <article class="player">
        {visual}
        <h3>{source}</h3><p>{"Stable Audio" if generated else "Bundled demo audio"}</p>
        <audio preload="metadata" src="{audio_source}"></audio>
        <input class="seek" type="range" min="0" max="100" value="0" aria-label="Playback position">
        <div class="times"><span>0:00</span><span>–:––</span></div>
        <div class="transport"><button class="play primary" aria-label="Play soundtrack">▶</button></div>
      </article>
    </section>
    <script>{(Path(__file__).parent / "player.js").read_text()}</script>''', unsafe_allow_javascript=True)


def closing():
    st.html('<footer><span>SceneSound</span><a href="#scene-direction">Back to studio</a></footer>')
