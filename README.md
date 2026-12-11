# Example media and credits

These files support different demonstrations. They are not all output from one model request. The saved prompt/generated MP3 document one historical MVP generation; the existing song and its longer preview document a different sample-audio route. A/B media and shortened footage support comparison.

Durations below were read from the supplied media with FFprobe during this repository review.

| File | Approximate duration | Role/provenance |
| --- | --- | --- |
| [scenesound_prompt.txt](scenesound_prompt.txt) | Text | Reviewed tense rainy-alley prompt: 10-second request, selected reference and constraints. |
| [scenesound_generated.mp3](scenesound_generated.mp3) | 10.03 s | Team-supplied Stable Audio result corresponding to the historical saved prompt; reviewers can play it without a new request. |
| [scenesound_test.mp3](scenesound_test.mp3) | 363.89 s | Existing music: **Echoes by Scott Buckley**, not output generated from the prompt. Used in local test fixtures as well as historical demo evidence. |
| [scenesound_test_preview.mp4](scenesound_test_preview.mp4) | 68.07 s | Historical nighttime-footage preview with the sample track, not the 10-second generation. |
| [preview-demo.mp4](preview-demo.mp4) | 10.00 s | Small synthetic moving-pattern video with audio; used by media integration test fixtures. |
| [demo_video.mp4](demo_video.mp4) | 10.01 s | Silent example footage loaded by Home, Preview & export, and the comparison demo helper. Original footage source/license: **FILL IN**. |
| [demo_audio_A.m4a](demo_audio_A.m4a) | 10.00 s | Comparison example A and audio-decoding test fixture. Generation/source details and permission: **FILL IN**. |
| [demo_audio_B.m4a](demo_audio_B.m4a) | 10.00 s | Comparison example B and audio-decoding test fixture. Generation/source details and permission: **FILL IN**. |

## Public assets outside this folder

- `static/home-demo.mp4`: Retained 10-second combined example containing video and audio, used by an audio regression fixture. The current Home page uses examples/demo_video.mp4 instead. Record its exact audio source/footage credit: **FILL IN**.
- `static/demo-preview.mp4` and `static/demo-audio.mp3`: retained demo assets; inspect references before removal.
- `static/feature-wave.png`, `static/feature-filmstrip.jpg` and `static/comparison-scene.jpg`: feature/branding assets. Record original sources/permissions: **FILL IN**.
- Root `screenshots/*.webp` and `docs/studio-desktop.*`: historical UI evidence, not current browser acceptance.

## Required sample-music credit

The following attribution applies to scenesound_test.mp3 and its use in scenesound_test_preview.mp4. Retain it with redistributed copies containing the song:

Echoes by Scott Buckley | www.scottbuckley.com.au  
Music promoted by https://www.chosic.com/free-music/all/  
Creative Commons CC BY 4.0  
https://creativecommons.org/licenses/by/4.0/

The supplied metadata does not identify the original nighttime-footage source. The team must supply it rather than treating generated audio as permission to redistribute unrelated footage. Do not upload routine user media or project backups into this curated folder.
