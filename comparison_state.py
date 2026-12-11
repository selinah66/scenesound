"""Project-scoped comparison records; no generation, network calls, or shared cache."""
from hashlib import sha256
import json

from audio_metadata import validate_metadata


def workspace(session, project_id):
    state = session.get("comparison_workspace")
    if not state or state.get("project_id") != project_id:
        state = {"project_id": project_id, "versions": {}, "previews": {}, "selected": None}
        session["comparison_workspace"] = state
    return state


def remember_version(state, result):
    """Integration hook for generated, edited, uploaded, and owner-checked saved audio.

    Accepts the main app's result dictionary. Optional name/mood/parent_version_id
    can be supplied by editing and iteration components. Return a stable tray ID.
    """
    if not result.get("data"):
        raise ValueError("Add a completed audio version first.")
    signature = result.get("signature") or ()
    result = {**result, "parent_version_id": result.get("parent_version_id", result.get("parent_version"))}
    # Storage IDs and editable names must not turn a reopened track into a new
    # take. Provider IDs distinguish generated takes; legacy/uploaded versions
    # fall back to their bytes and original descriptive fields.
    metadata = ({"generation_id": result["generation_id"]} if result.get("generation_id") else
                {key: result.get(key) for key in ("prompt", "parent_version_id", "filename")})
    identity = sha256(result["data"] + json.dumps(metadata, sort_keys=True, default=str).encode()).hexdigest()
    if identity not in state["versions"]:
        state["versions"][identity] = {
            **result, "version_id": identity,
            "name": result.get("name") or result.get("version_name") or result.get("filename") or "Untitled soundtrack",
            "mood": result.get("mood") or (signature[1] if len(signature) > 1 else "Unspecified"),
        }
    else:
        existing = state["versions"][identity]
        # Enrich a generated version when its owner-checked saved record opens,
        # while preserving any unsaved name edit in the current session.
        for field in ("id", "mood", "version_name", "feedback", "parent_version_id", "attempt_id"):
            if result.get(field) is not None:
                existing[field] = result[field]
    return identity


def rename_version(session, project_id, version_id, name):
    """Commit a name before widgets render, keeping this project's aliases in sync."""
    state = session.get('comparison_workspace') or {}
    if state.get('project_id') != project_id or version_id not in state.get('versions', {}):
        raise ValueError('Open this soundtrack in its project before renaming it.')
    name = validate_metadata({'version_name': name})['version_name']
    version = state['versions'][version_id]
    references = set(_record_aliases(version))

    def matches(row):
        if not isinstance(row, dict) or row.get('project_id', project_id) != project_id:
            return False
        if row is version:
            return True
        # Distinct generated/edited takes can share a content-addressed media ID.
        for field in ('generation_id', 'edit_id'):
            if row.get(field) and version.get(field) and row[field] != version[field]:
                return False
        if references.intersection(_record_aliases(row)):
            return True
        if row.get('version_id') in {version_id, version.get('generation_id'), version.get('edit_id')} - {None}:
            return True
        return (row.get('data') == version['data'] and
                all(row.get(field) == version.get(field)
                    for field in ('generation_id', 'edit_id', 'filename', 'prompt', 'parent_version_id')))

    rows = [session.get(key) for key in (
        'audio_result', 'studio_selected_audio', 'studio_uploaded_audio', 'opened_saved_media')]
    rows += session.get('audio_versions', []) + session.get('edited_audio_versions', [])
    rows += session.get('_studio_version_history', {}).get(project_id, [])
    rows += list(state['versions'].values())
    for row in rows:
        if matches(row):
            row.update(name=name, version_name=name)
    # An editor's earlier custom label must not restore the old comparison name.
    library = session.get(f'{project_id}_editor_library')
    if isinstance(library, dict):
        stable = str(version.get('generation_id') or version.get('edit_id') or version.get('id') or version_id)
        library.setdefault('names', {})[stable] = name
    return name


def preview_identity(video_bytes, version, seconds):
    return (sha256(video_bytes).hexdigest(), sha256(version["data"]).hexdigest(), seconds)


def choose_version(state, version_id):
    if version_id not in state["versions"]:
        raise ValueError("Choose an available soundtrack.")
    state["selected"] = version_id



def _record_aliases(record):
    """Stable references to a take, independent of its editable display name."""
    values = [('saved', record.get('id')),
              ('generation', record.get('generation_id') or record.get('provider_id')),
              ('edit', record.get('edit_id'))]
    return [(kind, value) for kind, value in values if isinstance(value, str) and value]


def soundtrack_options(state, library):
    """Combine open/saved aliases once while keeping stable picker selections.

    A just-generated take may not have its Storage ID yet, while the saved
    metadata already does. Its provider ID still identifies the same take.
    Do not merge different generation IDs merely because their bytes match.
    """
    keys = state.setdefault('picker_keys', {})
    options = {}
    aliases = {}

    def add(record, key):
        references = _record_aliases(record)
        candidates = dict.fromkeys(key for ref in references for key in aliases.get(ref, []))
        def compatible(key):
            other = options[key]
            for field in ('generation_id', 'edit_id'):
                if record.get(field) and other.get(field) and record[field] != other[field]:
                    return False
            return True
        existing = next((key for key in candidates if compatible(key)), None)
        if existing is not None:
            canonical = options[existing]
            # Owner-checked library metadata can supply a confirmed ID without
            # replacing the current take's bytes or an in-progress name edit.
            if record.get('id') and not canonical.get('id'):
                canonical['id'] = record['id']
            for ref in references:
                if existing not in aliases.setdefault(ref, []):
                    aliases[ref].append(existing)
            return existing
        if key in options:
            key = key + ':' + str(len(options))
        options[key] = record
        for ref in references:
            aliases.setdefault(ref, []).append(key)
        return key

    for identity, version in state['versions'].items():
        key = keys.setdefault(identity, 'saved:' + version['id'] if version.get('id') else 'open:' + identity)
        keys[identity] = add(version, key)
    for media_id, record in library.items():
        add(record, 'saved:' + media_id)
    return options
