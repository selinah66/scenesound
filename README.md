# SceneSound — AI Sound Design Studio
### Prototype 2: Conversational Audio Refinement

> **Branch:** `prototype-2-cici-and-beamlak` · **MVP baseline:** `62479f4`
> **TAC 459 Generative AI and NLP** · Powered by Stability AI · Stable Audio 3.0

---

## What is SceneSound?

SceneSound is a creative AI tool that helps filmmakers and storytellers generate,
refine, and personalize sound for their videos. Upload a clip, describe your
scene, and iterate conversationally until the soundtrack fits perfectly.

**Prototype 2 focus — Conversational Refinement:**
> Generate initial audio → listen → type natural-language feedback
> → receive an AI-revised prompt → generate a refined soundtrack → repeat.

---

## Quick start

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py --server.port 8502
# Open http://localhost:8502
```

The app opens in **Offline Demo** mode. No API key or Stability AI credits are
needed to explore the full multi-round iteration workflow.

For live generation, add your credentials to `.streamlit/secrets.toml`
(see [`docs/deployment.md`](docs/deployment.md)).

---

## Prototype 2 feature summary

| Feature | Status |
|---|---|
| Premium dark-mode SceneSound UI | ✅ |
| Three-column creative studio layout | ✅ |
| Drag-and-drop video upload + preview | ✅ |
| MP4 duration extraction (pure Python) | ✅ |
| TF-IDF / cosine-similarity sound references | ✅ |
| Automatic prompt building (no manual steps) | ✅ |
| Editable prompt review (optional advanced mode) | ✅ |
| Offline Demo mode (zero API cost) | ✅ |
| Live Stable Audio 3.0 generation | ✅ |
| Real audio waveform player (Web Audio API) | ✅ |
| Browser-side video + audio sync preview | ✅ |
| **Conversational refinement (chat interface)** | ✅ ← Pair 2 signature feature |
| Quick refinement suggestions | ✅ |
| Rule-based feedback interpreter (offline) | ✅ |
| Optional Gemini LLM feedback interpreter | ✅ (configure GEMINI_API_KEY) |
| Cumulative preference retention across rounds | ✅ |
| Structured feedback controls (secondary) | ✅ |
| Multi-round version history | ✅ |
| Version restore and continue refining | ✅ |
| Download any version (MP3) | ✅ |
| Downloadable iteration log (Markdown) | ✅ |
| File-backed shared generation quota | ✅ |
| Invite-passcode tester access control | ✅ |
| Per-session and global generation caps | ✅ |
| Rate-limiting cooldown | ✅ |
| Deployment documentation | ✅ |
| Mobile-responsive layout | ✅ |
| Stability AI attribution | ✅ |
| 20 offline unit tests (0 paid API calls) | ✅ |

---

## TAC 459 class concepts — where they appear

This prototype actively uses all required class concepts. None have been
replaced with generic LLM calls.

| Concept | Implementation | Location |
|---|---|---|
| **Text preprocessing & normalization** | `preprocess_text` lowercases, strips punctuation, normalises apostrophes | `mvp/nlp.py` |
| **Regular expressions** | `re.sub` for punctuation cleanup; `re.compile` for duration-line and revision-block replacement; feedback extraction patterns | `mvp/nlp.py`, `mvp/iteration.py`, `mvp/refinement.py` |
| **TF-IDF vectorization** | `TfidfVectorizer(ngram_range=(1,2))` fitted on the reference collection | `mvp/nlp.py` |
| **Unigrams and bigrams** | `ngram_range=(1, 2)` captures single words and word-pairs | `mvp/nlp.py` |
| **Cosine similarity** | `cosine_similarity(query_vector, document_vectors)` ranks references | `mvp/nlp.py` |
| **Contextual retrieval** | Retrieved references are presented as selectable sound cards; scores shown on request | `mvp/nlp.py`, `app.py` |
| **Prompt construction** | `build_prompt` combines audio type, scene, mood, duration, and selected references into a structured generation prompt | `mvp/prompts.py` |
| **Prompt engineering** | `build_revised_prompt` applies structured feedback and cumulative preferences without contradicting prior directives; `interpret_conversational_feedback` translates natural language into structured edits | `mvp/iteration.py`, `mvp/refinement.py` |
| **Generative AI API** | Stability AI Stable Audio 3.0 (async REST); optional Gemini API for LLM feedback interpretation | `mvp/audio.py`, `mvp/refinement.py` |

---

## Project structure

```
scenesound/
├── app.py                      ← SceneSound Studio (Streamlit)
├── requirements.txt
├── data/
│   ├── sound_descriptions.csv  ← TF-IDF retrieval corpus
│   ├── sound.csv
│   └── test_audio.mp3          ← Offline demo audio
├── mvp/
│   ├── nlp.py                  ← TF-IDF retrieval pipeline
│   ├── prompts.py              ← Prompt construction
│   ├── audio.py                ← Stable Audio 3.0 API
│   ├── iteration.py            ← Version tracking, prompt revision, preference merging
│   ├── refinement.py           ← Conversational feedback interpretation (rule-based + Gemini)
│   ├── safeguards.py           ← API quota, rate limiting, access control
│   ├── studio_player.py        ← Web Audio waveform + video sync component
│   └── video_utils.py          ← Pure-Python MP4 metadata extraction
├── tests/
│   ├── test_audio.py           ← 14 mocked Stable Audio API tests
│   └── test_iteration.py       ← 6 iteration helper + Streamlit AppTest tests
├── docs/
│   ├── deployment.md           ← Deployment, secrets, and safeguards guide
│   └── stable_audio.md         ← Stable Audio integration notes
└── .streamlit/
    └── secrets.toml            ← Local secrets (git-ignored)
```

---

## User flow

```
UPLOAD VIDEO → DESCRIBE SCENE → FIND SOUND REFERENCES (TF-IDF)
  → BUILD PROMPT (prompt engineering) → GENERATE SOUNDTRACK (Stable Audio)
  → LISTEN (waveform player + video sync) → TYPE FEEDBACK (conversational)
  → INTERPRET CHANGES (rule-based / Gemini) → GENERATE REFINED SOUNDTRACK
  → LISTEN AGAIN → REPEAT → DOWNLOAD PREFERRED VERSION
```

---

## API integrations

| Integration | Purpose | Key location |
|---|---|---|
| Stability AI Stable Audio 3.0 | Audio generation | `STABILITY_API_KEY` in secrets |
| Google Gemini (optional) | LLM feedback interpretation | `GEMINI_API_KEY` in secrets |

SceneSound is not an official Stability AI product or endorsed partner.

---

## Audio attribution

Test audio (data/test_audio.mp3) — used only in Offline Demo mode:

> Echoes by Scott Buckley | www.scottbuckley.com.au
> Music promoted by https://www.chosic.com/free-music/all/
> Creative Commons CC BY 4.0 | https://creativecommons.org/licenses/by/4.0/

---

## Deployment

See [`docs/deployment.md`](docs/deployment.md) for Railway deployment (environment
variables, persistent volume setup, health checks), local `.streamlit/secrets.toml`
configuration, and spending safeguards. See [`AGENTS.md`](AGENTS.md) for
engineering guidelines and branch/security rules.

Do not commit, push, or deploy without explicit team approval.
