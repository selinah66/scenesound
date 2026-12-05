# SceneSound Prototype 2 — Agent & Engineering Guidelines

## Stack & Architecture
- **Framework:** Python + Streamlit (`app.py`), single-instance deployment (`railway.toml`, `Procfile`, `.streamlit/config.toml`).
- **Course NLP Pipeline (TAC 459):** Preserve `mvp/nlp.py` (text normalization, regex, TF-IDF unigrams/bigrams, cosine similarity) and `mvp/prompts.py`. Do not replace retrieval with generic LLM calls.
- **Pair 2 Iteration & Refinement:** `mvp/iteration.py`, `mvp/refinement.py` (rule-based offline fallback + gated optional Gemini), `mvp/studio_player.py`, `mvp/video_utils.py`.
- **Member 3 Stable Audio & Safeguards:** `mvp/audio.py` (async job submission + non-blocking `Check status`, never retry POST) and `mvp/safeguards.py` (config helper, `hmac.compare_digest` passcode check, atomic fail-closed quota reservation).

## Local Development & Test Commands
- Run locally on port `8502`:
  `python3 -m streamlit run app.py --server.port 8502`
- Run the offline test suite (0 live API calls):
  `python3 -m unittest discover -s tests -v`

## Branch & Collaboration Rules
- Work **only** on branch `prototype-2-cici-and-beamlak`.
- Do **not** merge, rebase, or pull from `main` (it contains another prototype's files), and do not modify other pairs' prototypes or port `8501`.

## Security & Prohibited Actions
- **Never** read, print, log, hardcode, or commit `.streamlit/secrets.toml` or actual API key values (`STABILITY_API_KEY`, `GEMINI_API_KEY`, `INVITE_PASSCODE`).
- Keep **Offline Demo** as the default mode; Offline Demo must never make external Stability AI or Gemini calls.
- Always reserve global quota atomically **before** any paid API call and fail closed if quota storage is unavailable or corrupted.
- Do **not** make live API calls during testing, and do **not** commit, push, or deploy to Railway without explicit user approval.
