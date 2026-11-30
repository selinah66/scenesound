# Video preview demo for Member 6

Run the project from the repository root with FFmpeg (including libx264 and AAC) on PATH and the Python requirements installed.

    python -m streamlit run app.py

1. Upload `examples/preview-demo.mp4`. Play a few seconds of the moving test pattern and listen for its steady tone. Pause it.
2. Click **Try sample audio (no API call)**. Play and pause the bundled `data/test_audio.mp3` to hear the replacement.
3. Under **Sample audio**, click **Preview with this audio**. Play the video directly below the button. The picture runs for ten seconds and the selected soundtrack starts at zero. Short audio leaves silence at the end. Longer audio ends with the picture.
4. Change the mood and replay. The preview stays available. Replace or remove the uploaded clip and the old combined player disappears.
5. With a completed Stable Audio result, use the same button under **Last completed audio**. Each section uses its own audio. Preview and replay use the saved bytes without calling Stable Audio.

For Streamlit Community Cloud, the root packages.txt lists FFmpeg. Verify this demo on the deployed URL before sharing the QR code.

## Member 6 local review

The Example section now includes a bundled video and its sample soundtrack before upload.
It is labeled **Demo — no API call**. Play either the video or the audio-only player;
starting one pauses the other. This is a moving test pattern, not footage analyzed by AI.
The generated-audio and uploaded-video workflow above remains separate from this fixed demo.

Review the static tagline, three-step instructions, side-by-side desktop layout, stacked
mobile layout, and About section. Try an empty scene, build and edit a prompt, click
Generate audio without a configured key, and use sample audio to preview an uploaded MP4.
Live generation still needs a team-owned Stability API key and is not part of this UI check.
