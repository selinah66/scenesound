# SceneSound · Prototype 1 · Annie + Lana

## This prototype allows users to have more control over their soundtrack by letting them shape the scene’s mood and write a separate prompt for each sound . Each soundtrack is further seperated into indivdual audio layers such as ambine, action effects, and music. The editing workspace further allows them to edit, trim, and have more personal control over the audio as if using a real audio editing software.

## Purpose

Prototype 1 gives filmmakers control over both the sounds they generate and how those sounds fit their footage. They can set the mood of a scene and give ambience, action effects, and music their own prompts, so they can keep the rain they like while asking for more urgent footsteps. In the editing workspace, they can audition takes against the picture, trim or fade each sound, and adjust its volume in the final mix.

## User flow

1. **Start a scene.** Upload a short MP4 and describe the setting, action, and intended feeling, or choose **Try the sample scene** for a key-free walkthrough.
2. **Choose tracks.** Review the suggested ambience, action/Foley, and music, user can select multiple tracks to compose a final audio generation.
3. **Direct one sound.** Under **Scene & mood**, adjust tone from dark to bright and energy from still to driven. Select a track, edit its prompt and intensity, and audition a demo take. To try a different direction, regenerate just that track. Earlier takes stay in the library.
4. **Edit against the picture.** Play the timeline, solo or mute tracks, adjust volume, trim a clip, and add fades. Organize takes in mood bins and use your preferred take in the mix.
5. **Save or export.** Save locally to revisit the edit. Download a selected clip or full mix as WAV or MP3. With uploaded footage, export an MP4 to review the mix against the picture.

## Prototype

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

Run these commands inside [`prototypes/prototype-1/`](https://github.com/selinah66/scenesound/tree/aa5334402c2eb53a49952dc1db4ff58017057b5b/prototypes/prototype-1). The shared MVP has its own entry point at the repository root.

## Screenshots

**Track suggestions.** Choose which sounds to bring into the workspace.

![Suggested tracks after choosing a sample scene](screenshots/suggestions.png)

**Editing workspace.** The footage sits above the track timeline, with saved takes on the left and the selected track’s controls on the right.

![Editing workspace after exporting the demonstration mix](screenshots/workspace.png)

Download the same local-demo mix as [WAV](exports/demo-mix.wav), [MP3](exports/demo-mix.mp3), or [video with audio](exports/demo-mix.mp4). These are browser exports from the checkpoint demo using synthesized tracks and test footage. They demonstrate editing and export. A real Stable Audio generation capture is still pending.

## Technical approach

| Component | Responsibility |
|---|---|
| [Streamlit entry point](../../prototype_app.py) and [component bridge](../../scene_editor/__init__.py) | Open the browser editor and route track requests to the Python backend. |
| [Mood model](../../mvp/mood.py) | Compare the written scene with labeled examples using TF-IDF similarity to suggest tone and energy coordinates. The filmmaker can move the suggested point. |
| [Editor backend](../../scene_editor/backend.py) and [audio client](../../mvp/audio.py) | Validate requests, track pending jobs, and associate a completed take with the settings used to request it. |
| [Timeline editor](../../scene_editor/frontend/editor.js) and [media export](../../scene_editor/frontend/media-export.js) | Apply track edits and mix controls in the browser, synchronize playback with footage, and encode the output. |



## Known limitations

- Scene and mood suggestions use the written description. The prototype does not analyze video frames. Suggested tracks can miss a specific cue or include a sound the filmmaker explicitly excluded; review them before opening the workspace.
- Local demo mode synthesizes category examples. Custom text-to-audio generation requires Stable Audio credentials and credits.
- Audio-only mix exports can follow the requested soundtrack length while MP4 follows the footage length. Check both durations when preparing assets for another editor.

### Browser storage and export behavior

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
