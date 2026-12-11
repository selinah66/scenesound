"""Project-scoped comparison records; no generation, network calls, or shared cache."""
from hashlib import sha256
import json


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


def preview_identity(video_bytes, version, seconds):
    return (sha256(video_bytes).hexdigest(), sha256(version["data"]).hexdigest(), seconds)


def choose_version(state, version_id):
    if version_id not in state["versions"]:
        raise ValueError("Choose an available soundtrack.")
    state["selected"] = version_id



def soundtrack_options(state, library):
    """One picker across open/saved takes; keep selection when a save adds an ID."""
    keys = state.setdefault('picker_keys', {})
    options = {}
    saved_keys = {}
    for identity, version in state['versions'].items():
        key = keys.setdefault(identity, 'saved:' + version['id'] if version.get('id') else 'open:' + identity)
        options[key] = version
        if version.get('id'):
            saved_keys[version['id']] = key
    for media_id, record in library.items():
        if media_id not in saved_keys:
            options.setdefault('saved:' + media_id, record)
    return options
