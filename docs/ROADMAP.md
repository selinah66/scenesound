# SceneSound — Final Product Roadmap

**Course:** USC TAC 459 (Fall 2026) · Group 4  
**Team Members:** Selina Hui · Annie Gu · Lana Do · Cici He · Beamlak Tesfaye · Jamie Chiang  
**Live Deployment:** [https://scenesound-jy4e.onrender.com/](https://scenesound-jy4e.onrender.com/)  
**Repository:** [https://github.com/selinah66/scenesound](https://github.com/selinah66/scenesound)  
**Source Document:** [SceneSoundRoadmapRev](https://drive.google.com/file/d/13cguAyXC_X4ep5o1FTZ2tUb06OR-X5A9/view?usp=drivesdk)

> **Product Overview & Value Proposition:** SceneSound helps filmmakers create the right sound for any scene. Describe the mood and AI drafts an editable prompt. Refine it with plain-English feedback, then generate a custom soundtrack with Stable Audio. Upload your clip to preview the audio against your footage, then edit, compare versions, and export.

---

## 1. Product Motivation and Context

SceneSound makes finding and shaping audio for a scene faster and more accessible for filmmakers using generative AI, while leaving creative decisions to the filmmaker. Stock tracks rarely match a scene's mood, pacing, or duration, and custom sound design is costly and slow for small teams, creating search, revision, and decision friction.

SceneSound keeps prompt revision, editing, and version comparison in one workspace tied to the same footage, rather than relying on isolated text-to-audio prompts. It depends on the Stable Audio API and human creative judgment. Success means a user can upload a clip, generate options, and preview them with the footage without long waits. SceneSound is an ideation and preview tool, so filmmakers keep control of the final soundtrack.

## 2. Target Users and Problems

Starter filmmakers, including high school and college students, are the primary users, along with independent filmmakers and small creative teams. They have limited budgets, audio experience, and time. Their main pain points are describing sound intentions, comparing options side by side, and making partial changes without starting over and losing what worked, like the rain and traffic.

## 3. Solution and Product Design

SceneSound's MVP allows filmmakers to upload a video, describe a scene, choose a mood and audio type, and review an editable prompt built from their description and selected sound references. Stable Audio then generated a soundtrack that users could play, download, or preview with the short video.

Each prototype explored a different part of the workflow. Prototype 1 added custom moods, editable prompts for individual tracks, and a workspace for trimming, mixing, and organizing takes. Prototype 2 lets users listen to a result, give feedback on what to keep or change, and generate a new version from a revised prompt; it also used scene imagery to illustrate possible use cases. Prototype 3 lets users switch between two soundtracks at the same point in the same clip.

The final product brings these ideas together in three steps: describe the scene, generate audio, and preview or export. Users who want more control can open the editor to trim and fade tracks, adjust the mix, and save versions in mood bins. They can then compare versions against the same footage and download their preferred audio or video.

The main tradeoff is balancing ease of use with creative control. Keeping editing and comparison optional simplifies the basic workflow. Short clips and generation limits help manage processing time and API costs, while editing and comparing existing tracks lets users explore alternatives without another generation.

## 4. Metrics and Success

Our metrics follow the user journey. Adoption counts new projects started, completion is the share of projects where a take is saved or exported within seven days, and retention is the share of filmmakers who start another project within 30 days. Engagement tracks how often users compare takes (A/B) before choosing, and efficiency counts prompt edits and regenerations before a take is chosen.

Speed, reliability, and creative fit act as guardrails: median time to first preview, share of requests returning playable audio, and a 1-to-5 fit rating. For the MVP, we only tracked whether a preview was produced, how long it took, and whether it played. *(Proposed product metrics are for post-capstone evaluation and have not yet been measured.)*

## 5. Go-to-Market, Risks, and Summary

We would start with independent creators, student filmmakers, and small content teams, using a free beta, community promotion, and then a freemium subscription with paid plans for more takes. Studios could pilot on one short film, and developers could integrate with an editing platform that pays per minute of audio. *(Monetization models are proposed post-capstone directions, not shipped billing features.)*

Each major risk has a safeguard. Firebase sign-in and ownership checks protect footage, users review prompts and hear takes before export, daily generation limits control cost, and we would evaluate licensing before professional use.

In summary, SceneSound combines the editing control of Prototype 1, the feedback-driven revision of Prototype 2, and the A/B decision-making of Prototype 3 in one three-step workflow, keeping a simple core path with optional advanced tools.

## 6. Technical Design

The NLP components below run locally, so only the final approved prompt is sent to Stable Audio:

- **Mood suggestion:** Uses TF-IDF and rule-based mood detection across 12 labeled scene examples (`mvp/mood.py`).
- **Sound reference retrieval:** Uses TF-IDF and cosine similarity to rank relevant descriptions from our 12-record CSV (`mvp/nlp.py`, `data/sound_descriptions.csv`).
- **Prompt construction:** Combines scene description, mood, intensity, duration, references, and exclusions into an editable prompt (`mvp/prompts.py`).
- **Conversational refinement:** Uses rule-based feedback interpretation and preference retention to revise prompts while preserving previous constraints (`mvp/refinement.py`, `mvp/iteration.py`).
- **Stable Audio API:** Stable Audio generates the audio based on the approved prompt (`mvp/audio.py`).
- **FFmpeg:** Combines the selected soundtrack with the footage for MP4 previews and exports, and applies volume, trim, and fade settings in video downloads (`scene_preview.py`).

### Reproducible Example

- **Scene:** `"A rainy city alley at night with distant sirens, no vocals, no music."`
- **Suggested mood:** Tense
- **Top reference:** rainy city alley with steady rain, distant traffic and dripping water
- **Explicit exclusions:** vocals, music
- **Revision feedback:** `"Make it softer and remove the sirens, keep the rain"` — The revised prompt adds softer intensity and siren-removal guidance while retaining the original exclusions.

This was verified through offline testing (`tools/run_offline_tests.py`), and the full technical details are also documented in [docs/PRD.md](PRD.md) and [docs/ARCHITECTURE.md](ARCHITECTURE.md).
