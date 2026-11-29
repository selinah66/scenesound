# SceneSound · Prototype 1 · Annie + Lana

This branch integrates Lana's editing workspace with Annie's independent sound
layers and the team's existing Python Stable Audio client. The starter MVP in
`app.py` remains available. No video-frame analysis is performed: the written
scene description and edited track prompt drive generation.

## Hosted prototype

**Live app:** https://prototype-1-annie-and-lana.streamlit.app/

The public app runs on free Streamlit Community Cloud and works independently
of Lana's laptop. Anyone with the link can explore it without signing in.
Free Community Cloud apps may sleep when idle and can be woken by a visitor.

The deployment source is [Lana's fork](https://github.com/lanado4/scenesound-annie-lana),
branch `prototype-1-annie-and-lana`, entry file `prototype_app.py`. Streamlit
requires repository admin access, so the deployment uses Lana's fork while team
work continues in `selinah66/scenesound`. Future team-branch updates need to be
synced to the deployment fork to appear on this hosted link.

Hosting is free; optional Stable Audio generation requires a separate valid API
key and provider credits. Demo mode works without a key. Hosting does not add
shared-project synchronization: project data and generated takes remain local
to each visitor's browser, as described below.

## Run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run prototype_app.py
```

Alternatively, run `app.py` and open **Prototype 1** in the page navigation.
For Streamlit Community Cloud, select branch `prototype-1-annie-and-lana` and
entry file `prototype_app.py`.

## Real Stable Audio

Both the original `main` MVP and Annie's branch already contain
`mvp/audio.py`, which submits text-to-audio jobs and retrieves completed MP3s.
The new interface calls that same module through `scene_editor/backend.py`.

Set `STABILITY_API_KEY` as a server environment variable or in Streamlit
Secrets (local `.streamlit/secrets.toml`, excluded by `.gitignore`):

```toml
STABILITY_API_KEY = "your-own-key"
```

You can also enter a session-only key in the app's **Generation setup**
password field. It stays in the Python session and is never sent to the editor
component, browser storage, Git, or logs.

1. Upload an MP4 under 25 MB and describe the scene, or try the sample.
2. Review the suggested sound layers and open the workspace.
3. Choose **Stable Audio**, select a track, review its prompt, and press
   **Generate Stable Audio take**. This submits one request and uses API credits.
4. Press **Check status** to retrieve that same job. Checking does not submit
   another generation. The previous take remains available while pending.
5. Completed audio becomes a new **Stable Audio** take with the exact submitted
   prompt, duration, mood, and intensity. Later edits cannot overwrite it.

Demo takes are synthesized locally and clearly labeled. They do not respond to
arbitrary prompt text. Changing to Stable Audio mode does not automatically
submit the existing demo tracks. A missing or invalid key produces a visible
configuration/provider error; the app never substitutes demo audio for a failed
Stable Audio request. Forgetting a job does not cancel it at the provider.

Live provider generation was intentionally left untested at Lana's request.
Offline tests cover the API contract and editor request/status/result path.

## Editing and organization

- Annie's mood suggestion uses her original TF-IDF reference model, with the
  draggable dark–bright / still–driven map and sliders. Custom/Other mood text
  is preserved.
- Add, rename, remove, or independently regenerate ambience, action/Foley, and
  music tracks. Control intensity, prompt, volume, mute, and solo per track.
- Original footage audio starts enabled and has its own volume, mute, and solo.
  A silent or unsupported source shows an unavailable source row.
- Trim by dragging a timeline edge or entering in/out times. Add fades while
  keeping the original take intact. Clip placement stays at its source time.
- Generations remain selectable in Saved takes. File takes in mood bins.
- Double-click a mood bin or use its pencil button to rename it. All takes
  remain in the renamed bin; original generation snapshots remain unchanged.
- Scene, mood, and intensity changes protect manual prompt edits. Review and
  explicitly apply an updated draft when desired.

## Save, export, and limits

Project metadata and edits save in browser local storage. Actual generated
audio saves in IndexedDB in that browser; demo audio is reconstructed from its
saved seed. Original footage stays in memory and must be reattached after a
reload. This is local project saving, not shared multi-user project storage.

Export WAV or MP3 for the selected clip or full audible mix. Export MP4 for the
uploaded video with the audible mix, including original audio when enabled.
Full-mix exports honor mute, solo, volume, trims, and fades. MP4 uses the source
video's length and browser recording support, encodes up to 1080p, and runs in
real time; keep the tab active. The sample storyboard cannot be exported as
video. Editing and export take place locally; only generation prompts go to
the provider through the Python server.

Browser storage is not a backup. Export important work before clearing browser
data or switching computers. This class prototype is not a deployed shared
project service.

## Validation

```bash
python -m unittest discover -s tests -v
```

The original API-contract tests and new backend integration tests make no live
API calls. Browser checks additionally cover bin renaming, prompt protection,
retaining generations and restoring their audio after reload, original-audio
mixing, and playable WAV/MP3/MP4 exports.

The client-side MP3 encoder is unmodified `lamejs` 1.2.1; its source and license
notices are included in `scene_editor/frontend/vendor`.
