"""Home with inline account access and owned-project selection."""
import streamlit as st
from firebase_ui import show_home_workspace
from ui.components import hero, features


def render(project, root, pages):
    hero(paged=True)
    st.markdown('Turn a scene description into a soundtrack, then combine it with your footage.')
    show_home_workspace(pages)
    features()
    st.subheader('Hear it in context')
    st.caption('Example video. Press play to preview it.')
    example = root / 'examples/demo_video.mp4'
    if example.exists():
        st.video(str(example))
    else:
        st.info('The example video is unavailable. Add examples/demo_video.mp4, or upload your own video on Preview & export.')

    st.divider()
    with st.container(key='home_faq'):
        st.subheader('Frequently asked questions')
        st.caption('Quick answers about credits, saving, video handling, and exports.')
        with st.expander('How do generation credits work?'):
            st.markdown(
                'Only clicking **Generate audio** or **Generate next version** sends a request to Stable Audio '
                'and uses API generation credits. Describing your scene, suggesting a mood, searching text references, '
                'building or editing prompts, uploading existing audio, playing tracks, comparing versions, '
                'combining audio with video, and downloading files do not consume Stable Audio generation credits or generate new audio.\n\n'
                'A deployment may configure an optional per-account daily generation limit (resetting at `00:00 UTC`) '
                'or leave it unlimited; your current daily usage is shown on **2 · Review & generate**. '
                'If you forget a pending request in the app, it only stops tracking that job—it does not cancel it '
                'on Stable Audio, so starting a new request may use another credit.'
            )
        with st.expander('Is my work automatically saved?'):
            st.markdown(
                'Submitted project work saves automatically to your private project, including your scene description, '
                'mood, audio type, duration, reviewed prompt, completed generated audio and version history, '
                'uploaded audio, selected source video, completed editor mixes (**Create version**), mood bins, '
                'version names, preferred comparison choice, and rendered main or selected comparison video previews.\n\n'
                'Unfinished timeline edits and **Keep alternative take** options in the Editor, unselected comparison '
                'renders, and unsubmitted form text are session-only and are not saved automatically. '
                'Same-tab browser reload only restores an active login session—render a version or download important '
                'files before signing out, reloading, or switching projects.'
            )
        with st.expander('Does SceneSound automatically analyze my video?'):
            st.markdown(
                'No. SceneSound does not analyze video frames or visual content to create sound. '
                'Your **written scene description**, mood, intensity, duration, and optional text references '
                'drive prompt construction and audio generation.\n\n'
                'When you upload an MP4 on **3 · Video preview & export**, SceneSound only inspects basic file metadata '
                '(such as clip duration, file size up to 100 MB, and whether an original audio track exists) '
                'so it can combine your chosen soundtrack with the footage.'
            )
        with st.expander('What can I download from SceneSound?'):
            st.markdown(
                '- **Generated soundtracks** (Generate & Compare): **MP3** (`audio/mpeg`).\n'
                '- **Uploaded audio** (Project library): your original uploaded format (`.mp3`, `.wav`, `.m4a`, `.ogg`, or `.flac`).\n'
                '- **Edited soundtracks** (Editor): completed versions saved with **Create version** download as **WAV** (`audio/wav`); '
                'direct exports from the Editor support **WAV** (audio), **MP3** (audio), or **MP4** (video with mix).\n'
                '- **Combined video previews** (Video preview & export / Compare): **MP4** (`video/mp4`).\n\n'
                'You can customize the file name before downloading without altering the file format or your saved project media.'
            )
