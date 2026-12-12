# Video preview and export — current final app

## User flow

1. Open Preview & export and upload an MP4 or choose Use example video.
2. Choose available audio; a sole recording is automatically used and labeled.
3. Open Video preview settings · volume, fade & original sound to adjust length, soundtrack volume, ending fade or whether to retain original scene audio.
4. Choose Combine audio + video. Play the combined result and Download final video.

Source footage playback is not the finished mix. The example footage is silent until combined with selected audio. Home currently plays the same silent examples/demo_video.mp4 footage. A soundtrack becomes audible after combination; static/home-demo.mp4 remains a separate historical combined fixture. Audio-only downloads retain the source recording; mix controls apply to the rendered video. Edited mixes are deliberately rendered audio versions.

## Technical approach

The active main preview path is `video_preview_ui.py` → `mvp/preview_cache.py` → `scene_preview.py`. FFprobe inspects uploaded footage and FFmpeg produces H.264/AAC MP4 output. `mvp/preview.py` is an older PyAV helper retained for the archived entry point; it is not the main final preview path.

| Behavior | Current implementation |
| --- | --- |
| Duration | Selected first portion of the clip, up to 30 seconds in the main preview UI. |
| Original sound | Replaced by default; may be retained and given its own volume when the source has audio. |
| Soundtrack | Starts at the beginning; main controls apply gain and an ending fade. |
| Short audio | Ends in silence for the remaining preview duration; no automatic looping. |
| Long audio | Trimmed to the selected preview length. |
| Output/cache | Private cache keyed by footage, audio, settings and renderer version; repeated matching renders can reuse output. |
| AI cost | Uses existing audio; no new audio generation is submitted. |

If rendering succeeds but its private cache save fails, the local result can still be played/downloaded. Fallback automatic saving is attempted; if it fails, the user can retry saving the same file. After a worker timeout, reopen the preview with the same settings. A live worker can still finish and publish its media ID. If the worker restarted before saving, retry after the six-minute lease expires. [Worker decision and restart test](RELEASE_VERIFICATION.md)

## Optional editor and comparison

The editor supports trims, fades, layered tracks, mute/solo, takes and mood bins. Its rendered WAV includes the audible mix; MP4 export avoids mixing original audio in twice. An unfinished timeline is browser/session state, so choose Create version to render and automatically save a completed mix.

Comparison supports up to four versions using the same footage/duration. Its preview path uses full soundtrack volume and replaces the original clip audio; it does not inherit the main Preview & export mix settings. Project soundtracks appear in one picker automatically. Names and preferred choices save automatically, as does the selected comparison video preview. The Combine soundtracks with video button explicitly creates each video comparison. The switching player remains in `comparison_player/player.py` as an active dependency.

## Assets and evidence

See [examples and full credits](../examples/README.md). The historical 68-second sample preview uses the Scott Buckley test song; it is not evidence that the 10-second generated MP3 was used. The synthetic pattern clip is a separate integration-test fixture. Historical screenshots do not certify the final hosted flow.

## Checks and limitations

Check FFmpeg/FFprobe, playable uploaded media, browser/system mute and short compatible clips first. Verify exported MP4 sound outside the browser, including original-audio mix behavior. Video is not automatically analyzed, and no automatic cue/beat/dialogue alignment is claimed. Record browser outcomes in [acceptance results](ACCEPTANCE_RESULTS.md).

References: [FFmpeg](https://ffmpeg.org/documentation.html), [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html), [Streamlit video](https://docs.streamlit.io/develop/api-reference/media/st.video).

The editor also includes A/B playback for two completed mix snapshots and inline playback of prepared audio/video downloads. These are retained from the latest uploaded repository.
