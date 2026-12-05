# SceneSound · Prototype 1 · Annie + Lana

## Purpose

Prototype 1 gives filmmakers control over both the sounds they generate and how those sounds fit their footage. They can set the mood of a scene and give ambience, action effects, and music their own prompts, so they can keep the rain they like while asking for more urgent footsteps. In the editing workspace, they can audition takes against the picture, trim or fade each sound, and adjust its volume in the final mix.

## Features

- Video upload and scene-based track suggestions
- Adjustable mood map and custom moods
- Per-track prompts, intensity, and regeneration
- Timeline trimming, fades, volume, mute, and solo
- Saved takes, mood bins, and local project saves
- WAV, MP3, and MP4 export

## User flow

1. **Start a scene.** Upload a short MP4 and describe the setting, action, and intended feeling, or choose **Try the sample scene** for a key-free walkthrough.
2. **Choose tracks.** Choose the ambience, Foley, and music tracks you want to bring into the workspace.
3. **Direct one sound.** Under **Scene & mood**, adjust tone from dark to bright and energy from still to driven. Select a track, edit its prompt and intensity, and audition a demo take. To try a different direction, regenerate just that track. Earlier takes stay in the library.
4. **Edit against the picture.** Play the timeline, solo or mute tracks, adjust volume, trim a clip, and add fades. Organize takes in mood bins and use your preferred take in the mix.
5. **Save or export.** Save locally to revisit the edit. Download a selected clip or full mix as WAV or MP3. With uploaded footage, export an MP4 to review the mix against the picture.

## Screenshots

**Track suggestions.** Choose which sounds to bring into the workspace.

![Suggested tracks after choosing a sample scene](prototypes/prototype-1/screenshots/suggestions.png)

**Editing workspace.** The footage sits above the track timeline, with saved takes on the left and the selected track’s controls on the right.

![Editing workspace after exporting the demonstration mix](prototypes/prototype-1/screenshots/workspace.png)

Download the same local-demo mix as [WAV](prototypes/prototype-1/exports/demo-mix.wav), [MP3](prototypes/prototype-1/exports/demo-mix.mp3), or [video with audio](prototypes/prototype-1/exports/demo-mix.mp4). These are browser exports from the checkpoint demo using synthesized tracks and test footage. They demonstrate editing and export.

## Example Run

Lana used a trimmed excerpt from Annie’s short film as the visual reference for a 12-second Stable Audio score. An older woman angrily bags her clothes, then hesitates at the trash bin. The cut gave Lana a specific moment to score: as the woman pauses, the violin should fall away to a single cello note, leaving room for the remembered question, “What’s your wish?”

[Open or download ExampleRun_Audio.mp3 (12 seconds)](https://raw.githubusercontent.com/selinah66/scenesound/prototype-1-annie-and-lana/prototypes/prototype-1/exports/ExampleRun_Audio.mp3)

**Prompt used**

> An old lady is angrily going through her closet to throw her old clothes away in a trash bag. Cut to her furiously opening the door and stomping outside to throw the trash bag to the bin. Then, before she puts the trash bag in, she hesitates, and we hear a voice over asking "what's her wish". I want the scene to feel melancholy at the begining and softer towards the end. Let's do a 12-second instrumental orchestral score for a quiet, emotional film scene. Begin with a plaintive solo violin over soft viola and cello. Use a simple, descending melody with a little tension in the bowing as an older woman angrily stuffs her old clothes into a trash bag and carries it outside. Underneath her frustration, the music should feel like she’s grieving something she isn’t ready to let go of. As she pauses just before dropping the bag into the bin, let the violin melody fall away and leave a single, soft cello note. Fade it almost to silence so her friend’s remembered question, “What’s your wish?”, has room to land. Keep the ending tender and unresolved. Score only. No vocals, spoken words, percussion, or sound effects.

## Technical approach

| Component | Responsibility |
|---|---|
| [Streamlit entry point](prototype_app.py) and [component bridge](scene_editor/__init__.py) | Open the browser editor and route track requests to the Python backend. |
| [Mood model](mvp/mood.py) | Compare the written scene with labeled examples using TF-IDF similarity to suggest tone and energy coordinates. The filmmaker can move the suggested point. |
| [Editor backend](scene_editor/backend.py) and [audio client](mvp/audio.py) | Validate requests, track pending jobs, and associate a completed take with the settings used to request it. |
| [Timeline editor](scene_editor/frontend/editor.js) and [media export](scene_editor/frontend/media-export.js) | Apply track edits and mix controls in the browser, synchronize playback with footage, and encode the output. |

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

## Shared MVP and course concepts

To explore the original single-prompt workflow, run `python -m streamlit run app.py` from the same environment. Enter a scene, choose a mood, audio type and duration, then select **Find sound ideas**. Pick any useful references, build the prompt, and edit or download it. The bundled test audio lets you try playback without using credits.

The MVP fits TF-IDF vectors to written sound references, filters by audio type, and ranks matches using cosine similarity. Its CSV stores a unique ID, audio type and description for each reference. The prompt builder combines the scene with the references the filmmaker selects. Prototype 1 extends this workflow with a mood map and independent track prompts. [Reference collection](data/sound_descriptions.csv) · [Retrieval code](mvp/nlp.py) · [Prompt builder](mvp/prompts.py) · [Class code reference](class_code_reference.md)

### Team responsibilities and prototype directions

| Member | Responsibility |
| --- | --- |
| 1 | Review and finish preprocessing and TF-IDF retrieval; curate the sound-description CSV. |
| 2 | Improve prompt construction and check that users can review and edit the prompt before generation. |
| 3 | Connect Stable Audio: submit requests, track generation IDs, check completion with a timeout, and retrieve audio. |
| 4 | Add playback and download; preserve audio in session state without triggering another generation. |
| 5 | Integrate the functions into Streamlit and check functionality on desktop and mobile browsers. |
| 6 | Design the UI/UX with Member 5, lead usability testing, deploy the website, and create the QR code. |

The team explored three creative decisions: Pair 1 directs individual sounds before generation, Pair 2 explores revising a take after feedback, and Pair 3 compares two soundtracks against the same footage.

### Validation and audio credit

Run `python -m unittest discover -s tests -v` to exercise the provider contract and editor backend with mocked requests. The **Example Run** above documents Lana’s separate Stable Audio run.

The MVP test music is *Echoes* by Scott Buckley, promoted by Chosic and licensed under Creative Commons Attribution 4.0. [Artist](https://www.scottbuckley.com.au/) · [Chosic](https://www.chosic.com/free-music/all/) · [License](https://creativecommons.org/licenses/by/4.0/)
