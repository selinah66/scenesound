"""Editable names for exported copies; never mutate saved media or generate audio."""
from hashlib import sha256
from pathlib import PurePath
import re


_MEDIA_SUFFIX = re.compile(r'\.(?:mp3|wav|m4a|mp4|ogg|flac|zip|txt|json|csv|pdf)$', re.I)


def _extension(filename):
    suffix = PurePath(str(filename)).suffix.lower()
    return suffix if re.fullmatch(r'\.[a-z0-9]{1,10}', suffix) else '.bin'


def download_filename(name, original_filename):
    """Keep the actual format, remove path characters, and bound the basename."""
    extension = _extension(original_filename)
    stem = str(name or '').strip()
    # Accept names pasted with an extension without duplicating/changing format.
    while _MEDIA_SUFFIX.search(stem):
        stem = _MEDIA_SUFFIX.sub('', stem).rstrip()
    stem = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]', '_', stem).strip(' .')[:100].rstrip(' .')
    stem = stem or 'scenesound'
    if re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', stem, re.I):
        stem = '_' + stem
    return stem + extension


def download_file(st, label, data, *, file_name, mime, key, identity='', suggested_name=None, **button_options):
    """Put an editable filename immediately above a standard download button.

    The widget is scoped to its location, project, bytes and suggested name.
    Editing it only changes the downloaded copy's name, never a Storage ID.
    Pass the caller's Streamlit boundary so this helper is also testable offline.
    """
    default = download_filename(suggested_name or file_name, file_name)
    extension = _extension(file_name)
    default = default[:-len(extension)]
    digest = sha256(data)
    digest.update(repr((identity, file_name, default)).encode())
    name = st.text_input(f'File name ({extension})', value=default, max_chars=120,
                         help='Name for the downloaded copy. The file format and saved soundtrack stay the same.',
                         key=f'{key}_filename_{digest.hexdigest()[:20]}')
    return st.download_button(label, data=data,
        file_name=download_filename(name, file_name), mime=mime, key=key, **button_options)
