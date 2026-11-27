# Video preview demo for Member 6

Run the project from the repository root with FFmpeg (including libx264 and AAC) on PATH and the Python requirements installed.

    python -m streamlit run app.py

1. Upload `examples/preview-demo.mp4`. Play a few seconds of the moving test pattern and listen for its steady tone. Pause it.
2. Click **Load test audio (no API call)**. Play and pause the bundled `data/test_audio.mp3` to hear the replacement.
3. Under **Test audio**, click **Preview with this audio**. Play the video directly below the button. The picture runs for ten seconds and the selected soundtrack starts at zero. Short audio leaves silence at the end. Longer audio ends with the picture.
4. Change the mood and replay. The preview stays available. Replace or remove the uploaded clip and the old combined player disappears.
5. With a completed Stable Audio result, use the same button under **Last completed audio**. Each section uses its own audio. Preview and replay use the saved bytes without calling Stable Audio.

For Streamlit Community Cloud, the root packages.txt lists FFmpeg. Verify this demo on the deployed URL before sharing the QR code.
