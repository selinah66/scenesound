# SceneSound — Video Preview and Media Examples

Documentation for the shared MVP’s video-preview feature in repository-root `mvp/preview.py` and its Streamlit controls in `app.py`.

## Purpose

Video previews let creators hear an existing soundtrack with their uploaded scene before downloading an MP4. The MVP combines selected audio with the footage locally using FFmpeg. It does not analyze the video or automatically place sound cues.

The same preview action supports completed Stable Audio results and bundled sample audio. Previewing, replaying, and downloading reuse saved audio; they do not submit another audio-generation request.

## Requirements and launch

- Install the repository’s Python dependencies in the project environment.
- Install FFmpeg with H.264 and AAC encoding support and make it available on PATH.
- Run from the repository root so shared imports and media paths resolve.

```bash
python -m pip install -r requirements.txt
ffmpeg -version
python -m streamlit run app.py
```

On macOS with Homebrew, `brew install ffmpeg` installs the media tool. Streamlit Community Cloud uses the system dependencies declared in root `packages.txt`.

## User flow

1. Upload an MP4 clip and review it in the source video player.
2. Generate audio and retrieve the completed result, or select **Try sample audio (no API call)**.
3. Under the desired audio result, select **Preview with this audio**.
4. Play the assembled video to review the selected soundtrack against the footage.
5. Select **Download video preview** to save the MP4. Download the audio separately if needed.

The fixed moving-pattern demo is a technical example, separate from an uploaded movie scene. Sample audio is an existing recording; loading it does not generate a soundtrack from the current written brief.

## Preview behavior

| Aspect | MVP behavior |
| --- | --- |
| Picture | Uses the uploaded clip. |
| Soundtrack | Uses the audio associated with the preview action: sample audio or the completed generated result. |
| Original clip sound | Replaced by the selected soundtrack. |
| Start time | Selected audio begins at the start of the clip. |
| Shorter audio | Padded with silence to match the video duration. |
| Longer audio | Trimmed to the video duration. |
| Output | MP4 video preview with audio, assembled through FFmpeg. |
| Generation credits | No new audio generation is submitted for preview assembly. |

There is no automatic looping, dialogue-preserving mix, timeline editor, or cue synchronization in this MVP. A short generated track may therefore leave silence over the remainder of a longer video.

## Supplied demonstration files

The team supplied these files from one demonstration session. The shared MVP README links them under `Examples/`; filenames below identify the assets regardless of where this document is stored.

| File | Contents and role |
| --- | --- |
| `scenesound_prompt.txt` | Saved text prompt requesting a tense rainy-alley soundscape with distant traffic, a selected reference, and a 10-second duration. |
| `scenesound_generated.mp3` | Approximately 10-second stereo generated result supplied for that demonstration. |
| `scenesound_test.mp3` | Approximately 6-minute-4-second sample recording, **“Echoes” by Scott Buckley**. It is existing music, not output generated from the saved prompt. |
| `scenesound_test_preview.mp4` | Approximately 68-second, 1920 × 1080 nighttime city-intersection preview using the sample music. Its audio matches the supplied test track; it is not the generated-audio preview. |
| `preview-demo.mp4` | A 10-second, 320 × 180 synthetic moving-color-pattern clip with an audio track, used as a small technical demonstration asset. |

The app’s bundled asset paths may differ from exported demonstration filenames. The original implementation notes refer to `data/test_audio.mp3` and `examples/preview-demo.mp4`; the submission’s exported evidence is documented in `Examples/`. Preserve paths that the application actually loads when organizing files.

## Technical approach

The interface passes the uploaded video and selected saved audio to the preview module. FFmpeg creates a combined MP4. The application retains the result during ordinary interactions so replaying or downloading does not require another audio generation.

When the uploaded clip changes or is removed, its previous combined preview should be invalidated. Changing a mood or prompt should not relabel an older saved audio result as newly generated. These are interaction checks for the application, not claims that every state transition was retested for this document.

## Verification evidence

The team reports successful hosted-app and sample-playback tests. Supplied screenshots show the generated-audio player and video-preview download controls. The exported media files were inspected to confirm their codecs, durations, dimensions, and the test preview’s use of the sample track.

This supports the documented export examples. It does not establish that the generated MP3 was used in the supplied 68-second preview, or verify every browser, mobile layout, or current deployment. No new paid generation was needed for this documentation review.

### Short review checklist

- Upload a compatible short clip and confirm source playback.
- Load sample audio, assemble a preview, and open the downloaded MP4.
- Confirm the selected audio replaces the original track and starts at zero.
- Test a shorter and longer soundtrack to check padding and trimming.
- Replace or remove the clip and confirm an obsolete preview is not shown as current.
- If a generated result is already available, preview it separately and check that ordinary playback/download actions do not resubmit generation.

## Known limitations and troubleshooting

| Issue | Check |
| --- | --- |
| FFmpeg missing | Confirm `ffmpeg -version` works on the machine running the app. |
| Export fails | Try a short, compatible MP4 and check available server resources. |
| Long silence after audio | The selected audio is shorter than the video; padding is expected. |
| Original dialogue disappears | Replacement is the MVP’s current behavior; use an external editor for a final mix. |
| Browser cannot play output | Try the downloaded MP4 in a local player and check codec compatibility. |
| Hosted preview differs from local behavior | Verify the host has the required system packages and sufficient resources. |

## Sample-music attribution

Retain this credit with the sample track and any distributed preview containing it:

Echoes by Scott Buckley | www.scottbuckley.com.au  
Music promoted by https://www.chosic.com/free-music/all/  
Creative Commons CC BY 4.0  
https://creativecommons.org/licenses/by/4.0/

The uploaded footage’s source was not identified by the supplied media metadata. Retain its original source information and any required attribution when redistributing it.

## References

- [FFmpeg documentation](https://ffmpeg.org/documentation.html)
- [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html)
- [Streamlit video](https://docs.streamlit.io/develop/api-reference/media/st.video)
