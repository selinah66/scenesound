> **Historical checkpoint.** This document records an earlier implementation/handoff. Use [current setup](RELEASE_SETUP.md), the [main README](../README.md) and [documentation index](README.md) for the integrated final app. Historical test reports below are not current acceptance evidence.

# Install the three-step flow and audio update

Apply this update to the same working branch as the previous page update. It is
based on that code and retains Firebase ownership, saved metadata and job safety.

1. Commit or preserve current work, then create a branch if needed:
   `git switch -c feature/studio-flow-audio-fixes`.
2. Copy the update ZIP's files into the existing project, preserving paths.
   The ZIP includes complete `ui/`, `studio_pages/` and `editing_workspace/`
   folders so unchanged frontend dependencies are not accidentally omitted.
3. Keep existing Firebase secrets, media, requirements and the rest of the project.
4. Run from the repository root:

   ```bash
   python -m unittest -v test_firebase_backend.py test_audio_metadata.py test_studio_pages.py test_audio_reliability.py
   python -m streamlit run app.py
   ```

## Main changes

- Public Home with feature cards and an audible prerecorded video example; no
  authentication or existing-project list is rendered there.
- Step 1 combines scene settings, duration, prompt creation and editing.
  Settings use a form, avoiding per-slider-change reruns. Create prompt scrolls
  to the editor. Prompt downloading and the repeated feature bar are removed.
- Step 2 contains the generation control, playback and audio download. Existing
  saved/uploaded soundtracks can be used without a new API call.
- Step 3 uploads/selects example footage and combines selected audio + video into
  an MP4 preview with a final-video download. Mix settings remain available.
- Both optional tools are kept under Optional tools. Extra header actions are
  omitted; the actual page navigation is retained. This interprets “top button”
  as the extra header/CTA control, not removal of navigation.
- Old sample-music controls are removed. Home's combined example and the example
  footage selector replace the confusing silent-video/sample-music flow.
- Larger grey/black audio controls. FFmpeg prepares complete PCM WAV playback;
  the editor embeds the audio bytes and parses PCM directly, with a conversion
  fallback for uploaded browser-unsupported codecs.
- Save version sends a completed mix to the current session so the preview and
  download actions appear below the editor. Save WAV to project makes it durable.

## No-credit acceptance test

1. Open Home while signed out. Check that it shows features and an example with
   sound, without a login form, project list or new-project form.
2. Enter Describe scene, sign in and open a test project.
3. Move the duration slider: the page should not rerun on each change. Create a
   prompt; check auto-scroll and edit the draft. There is no Download prompt.
4. On Generate audio, use existing saved audio or upload an MP3/M4A/WAV. Verify
   the larger player works. A real generation is optional for this UI check.
5. On Preview & export, choose Use example video. The raw footage is silent;
   choose Combine audio + video and play the resulting MP4, which has sound.
   Download it and play the downloaded file locally.
6. On the optional editor, play a source, change trim/volume, and Save version.
   Preview the mix with video using the button below the editor; download audio
   or final video. Save WAV to project if you want it after logout.
7. In comparison, select two versions and Build comparison previews. Switch
   soundtracks and check selected audio/video downloads.
8. Check the hosted site on a phone. Keep a recorded demo and downloaded outputs
   for presentation fallback.

All 47 local checks passed. Audio checks used real FFmpeg and a Node PCM-decoder
check, not a live provider or physical-speaker test. Full Streamlit rendering,
scrolling/contrast, browser autoplay policies and Firebase deployment must be
verified locally/hosted. The first four UI-routing checks are offline substitutes,
not a claim of a browser test. No paid generation was submitted.

Historical `docs/studio-pages.md` describes the previous four-page layout; this
file and the current README describe the new flow.
