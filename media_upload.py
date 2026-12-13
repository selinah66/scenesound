"""Private upload intake. Only server-created tickets select staging objects."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory

from cloud_storage import _bucket, _context, _file_info, _FORMATS, CloudStorageError
from rate_limits import check_upload_rate_limit, RateLimitExceeded

MIME = {ext: mime for mime, (_, extensions, _) in _FORMATS.items() for ext in extensions}
DEMUX = {'.mp4': 'mov', '.m4a': 'mov', '.mp3': 'mp3', '.wav': 'wav',
         '.flac': 'flac', '.ogg': 'ogg'}


def details(name, size, kind):
    if not isinstance(name, str) or '/' in name or '\\' in name:
        raise CloudStorageError('Choose a file name without folders.')
    mime = MIME.get(Path(name).suffix.lower())
    name, actual, limit = _file_info(name, mime)
    if actual != kind:
        raise CloudStorageError(f'Choose a supported {kind} file.')
    if kind == 'video':
        try:
            limit = min(limit, max(5, int(os.getenv('SCENESOUND_MAX_VIDEO_MB', '100'))) * 1024**2)
        except ValueError:
            pass
    if type(size) is not int or not 0 < size <= limit:
        raise CloudStorageError(f'Choose a nonempty {kind} file up to {limit // 1024**2} MB.')
    return name, mime


def validate(data, name, kind):
    name, mime = details(name, len(data), kind)
    fmt = DEMUX[Path(name).suffix.lower()]
    if fmt == 'mov' and data[4:8] != b'ftyp':
        raise CloudStorageError('Choose a valid MP4 video or M4A audio file.')
    try:
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'media'
            path.write_bytes(data)
            source = ['-v', 'error', '-protocol_whitelist', 'file', '-f', fmt, '-i', str(path)]
            info = json.loads(subprocess.check_output(
                ['ffprobe', *source, '-show_entries',
                 'format=duration:stream=codec_type,duration,width,height:stream_disposition=attached_pic',
                 '-of', 'json'], stderr=subprocess.DEVNULL, timeout=15))
            streams = [s for s in info['streams'] if not s.get('disposition', {}).get('attached_pic')]
            video = [s for s in streams if s['codec_type'] == 'video']
            if not any(s['codec_type'] == kind for s in streams) or (kind == 'audio' and video):
                raise ValueError
            if any(s['width'] * s['height'] > 4096 * 2160 for s in video):
                raise CloudStorageError('Choose video up to 4K resolution.')
            lengths = [float(info['format']['duration'])]
            lengths.extend(float(s['duration']) for s in streams if s.get('duration') not in (None, 'N/A'))
            if not all(math.isfinite(x) and x > 0 for x in lengths):
                raise ValueError
            if max(lengths) > 30.05 or (video and float(video[0].get('duration', lengths[0])) < 1):
                raise CloudStorageError('Use up to 30 seconds of audio or 1–30 seconds of video.')
            subprocess.run(['ffmpeg', '-nostdin', '-xerror', *source, '-map',
                            '0:V:0' if video else '0:a:0', *(['-map', '0:a:0?'] if video else []),
                            '-t', '31', '-abort_on', 'empty_output', '-f', 'null', '-'],
                           stderr=subprocess.DEVNULL, timeout=45, check=True)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        raise CloudStorageError('File could not be decoded. Check its format or re-export the clip.') from None
    return mime


@dataclass(frozen=True)
class Ticket:
    owner: str
    project: str
    name: str
    mime: str
    size: int
    nonce: str
    expires: datetime

    @property
    def path(self):
        return 'staging/' + self.nonce


def issue(session, project, kind, name, size):
    name, mime = details(name, size, kind)
    owner, app, _ = _context(session, project)
    try:
        check_upload_rate_limit(owner)
        ticket = Ticket(owner, project, name, mime, size, secrets.token_hex(32),
                        datetime.now(timezone.utc) + timedelta(minutes=5))
        url = _bucket(app).blob(ticket.path).generate_signed_url(
            version='v4', expiration=ticket.expires, method='PUT', content_type=mime,
            headers={'Content-Length': str(size), 'x-goog-if-generation-match': '0'})
        return ticket, url
    except RateLimitExceeded as exc:
        raise CloudStorageError(str(exc)) from None
    except Exception:
        raise CloudStorageError('Upload authorization failed. Check storage signing configuration.') from None


def receive(session, project, ticket, nonce):
    owner, app, _ = _context(session, project)
    if (ticket.owner, ticket.project, ticket.nonce) != (owner, project, nonce):
        raise CloudStorageError('Choose a new file in this project.')
    if datetime.now(timezone.utc) >= ticket.expires:
        raise CloudStorageError('Upload expired. Select the file again.')
    try:
        blob = _bucket(app).blob(ticket.path)
        blob.reload(timeout=15)
        generation = int(blob.generation)
        try:
            if blob.size != ticket.size or blob.content_type != ticket.mime or blob.content_encoding:
                raise CloudStorageError('Upload does not match the requested file.')
            data = blob.download_as_bytes(if_generation_match=generation, timeout=60, raw_download=True)
            if len(data) != ticket.size:
                raise CloudStorageError('Incomplete upload. Choose the file again.')
            validate(data, ticket.name, ticket.mime.split('/')[0])
            return data
        finally:
            try:
                blob.delete(if_generation_match=generation, timeout=10)
            except Exception:
                pass  # Staging lifecycle rule is the backstop.
    except CloudStorageError:
        raise
    except Exception:
        raise CloudStorageError('Upload unavailable. Choose the file again.') from None


JS = """
export default function({parentElement: root, data, setTriggerValue}) {
  let input = root.querySelector('input');
  if (!input) {
    input = document.createElement('input');
    input.type = 'file';
    const status = document.createElement('div');
    status.setAttribute('role','status');
    root.append(input, status);
  }
  const status = input.nextElementSibling;
  input.accept = data.accept;
  input.setAttribute('aria-label', data.label);
  input.onchange = () => {
    const file = input.files[0];
    if (!file) return;
    input.pendingFile = file;
    input.disabled = true;
    status.textContent = 'Checking file…';
    setTriggerValue('request', {name:file.name, size:file.size});
  };
  if (!data.url) {
    input.disabled = false;
    if (data.reset) {input.value = ''; status.textContent = '';}
    return;
  }
  if (input.dataset.sent === data.nonce) return;
  input.dataset.sent = data.nonce;
  const file = input.pendingFile;
  delete input.pendingFile;
  status.textContent = 'Uploading…';
  (async () => {
    try {
      if (!file) throw Error();
      const res = await fetch(data.url, {method:'PUT', body:file, credentials:'omit',
        headers:{'Content-Type':data.mime,'x-goog-if-generation-match':'0'}});
      if (!res.ok) throw Error();
      status.textContent = 'Validating media…';
      setTriggerValue('finished', data.nonce);
    } catch {
      setTriggerValue('finished', 'failed');
    }
  })();
}
"""


def upload_files(project, kind, label, key, multiple=False):
    """Return validated files on selection. The caller owns normal project autosave."""
    import streamlit as st
    extensions = [ext for ext, mime in MIME.items() if mime.startswith(kind + '/')]
    try:
        video_mb = min(100, max(5, int(os.getenv('SCENESOUND_MAX_VIDEO_MB', '100'))))
    except ValueError:
        video_mb = 100
    st.caption(f'MP4 · 1–30 seconds · {video_mb} MB' if kind == 'video' else 'MP3, WAV, M4A, OGG or FLAC · up to 30 seconds · 25 MB')
    state = st.session_state
    if os.getenv('SCENESOUND_DIRECT_UPLOADS') != '1':
        files = st.file_uploader(label, type=[ext[1:] for ext in extensions],
                                 accept_multiple_files=multiple, key=key)
        for file in (files or []) if multiple else ([files] if files else []):
            try:
                details(file.name, file.size, kind)
                data = file.getvalue()
                fingerprint = (file.name, sha256(data).digest())
                if state.get(key + '_checked') != fingerprint:
                    validate(data, file.name, kind)
                    state[key + '_checked'] = fingerprint
                yield file.name, data
            except CloudStorageError as exc:
                st.error(str(exc))
        return

    pid = project['id']
    slot = f'direct_{pid}_{key}'
    session = state['firebase_session']
    pending = state.get(slot)
    component = st.components.v2.component('scenesound_private_upload', js=JS)
    st.write(label)
    props = dict(accept=','.join(extensions), label=label, reset=not pending)
    if pending:
        ticket, url = pending
        props.update(url=url, nonce=ticket.nonce, mime=ticket.mime)
    result = component(key=slot + '_picker', data=props, on_request_change=lambda: None,
                       on_finished_change=lambda: None)
    try:
        if result.request:
            request = result.request
            if not isinstance(request, dict):
                raise CloudStorageError('Select the file again.')
            state[slot] = issue(session, pid, kind, request.get('name'), request.get('size'))
            st.rerun()
        if result.finished and pending:
            state.pop(slot, None)
            if result.finished == 'failed':
                raise CloudStorageError('Upload failed or expired. Choose the file again.')
            data = receive(session, pid, ticket, result.finished)
            state.pop('_comparison_library_index', None)
            yield ticket.name, data
            st.rerun()
    except CloudStorageError as exc:
        state.pop(slot, None)
        state[slot + '_warning'] = str(exc)
        st.rerun()
    if slot + '_warning' in state:
        st.error(state.pop(slot + '_warning'))
