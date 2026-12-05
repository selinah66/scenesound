"""Use SceneSound's shared main-app branding in the comparison prototype."""
from html import escape
from inspect import signature
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent


def _asset(repo_root: Path, relative_path: str) -> str:
    """Prefer the main app's assets; bundled copies support older branches."""
    shared = repo_root / relative_path
    path = shared if shared.is_file() else HERE / "assets" / Path(relative_path).name
    return path.read_text(encoding="utf-8")


def load_styles(repo_root: Path) -> None:
    fonts = "@import url('https://fonts.googleapis.com/css2?family=Michroma&family=Manrope:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@400;500&display=swap');"
    tokens = _asset(repo_root, "static/tokens.css")
    base = _asset(repo_root, "ui/studio.css")
    comparison = (HERE / "comparison.css").read_text(encoding="utf-8")
    st.html(f"<style>{fonts}\n{tokens}\n{base}\n{comparison}</style>")


def _html_with_optional_script(markup: str, script: str) -> None:
    # Older Streamlit releases keep the styled text logo and native players.
    if "unsafe_allow_javascript" in signature(st.html).parameters:
        st.html(f"{markup}<script>{script}</script>", unsafe_allow_javascript=True)
    elif markup:
        st.html(markup)


def header(repo_root: Path) -> None:
    st.html('''<header class="site-header comparison-header"><nav aria-label="Comparison navigation">
      <a class="logo" href="#comparison-top"><i aria-hidden="true"></i>SceneSound</a>
      <div class="nav-links"><a href="#comparison-settings">Scene</a>
        <a href="#comparison-versions">Versions</a><a href="#comparison-choice">Choose &amp; export</a></div>
      <a class="button primary" href="#comparison-settings">Start comparing</a>
    </nav></header>''')
    markup = '''<section class="hero comparison-hero" id="comparison-top">
      <h1 class="visually-hidden">SceneSound soundtrack comparison</h1>
      <p class="comparison-kicker">THE SOUND STUDIO / COMPARISON PROTOTYPE</p>
      <div class="wordmark-host"><canvas role="img" aria-label="SceneSound"></canvas>
        <div class="metal-wordmark" aria-hidden="true">SceneSound</div></div>
      <div class="hero-copy"><p class="tagline">Find the soundtrack that fits your scene.</p>
        <p class="comparison-intro">Describe the mood, preview two sound directions,
          and choose your favorite.</p>
        <ol class="workflow" aria-label="Comparison workflow">
          <li><span>1</span>Describe</li><li><span>2</span>Compare</li>
          <li><span>3</span>Choose &amp; export</li>
        </ol>
      </div>
    </section>'''
    _html_with_optional_script(markup, _asset(repo_root, "ui/metal-wordmark.js"))


def section(kicker: str, title: str, lead: str, anchor: str) -> None:
    st.html(f'''<div class="comparison-section" id="{escape(anchor, quote=True)}">
      <p class="comparison-kicker">{escape(kicker)}</p>
      <h2>{escape(title)}</h2><p class="comparison-lead">{escape(lead)}</p>
    </div>''')


def version_heading(label: str, style: str) -> None:
    safe_label, safe_style = escape(label), escape(style)
    st.html(f'''<div class="comparison-version-heading">
      <span class="comparison-version-badge">{safe_label}</span>
      <div><p class="comparison-kicker">SOUND DIRECTION {safe_label}</p>
        <h3>Version {safe_label}</h3></div>
    </div><p class="comparison-style">{safe_style}</p>''')


def footer(repo_root: Path) -> None:
    st.html('''<footer><span>SceneSound <span class="comparison-footer-note">/ A TAC 459 student prototype</span></span>
      <a href="#comparison-top">Back to top ↑</a></footer>''')
    # Reuse the main app's player behavior so soundtracks do not overlap.
    _html_with_optional_script("", _asset(repo_root, "ui/player.js"))
