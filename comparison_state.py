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
    metadata = {key: result.get(key) for key in
                ("prompt", "generation_id", "parent_version_id", "id", "filename")}
    identity = sha256(result["data"] + json.dumps(metadata, sort_keys=True, default=str).encode()).hexdigest()
    if identity not in state["versions"]:
        state["versions"][identity] = {
            **result, "version_id": identity,
            "name": result.get("name") or result.get("filename") or "Untitled soundtrack",
            "mood": result.get("mood") or (signature[1] if len(signature) > 1 else "Unspecified"),
        }
    return identity


def preview_identity(video_bytes, version, seconds):
    return (sha256(video_bytes).hexdigest(), sha256(version["data"]).hexdigest(), seconds)


def choose_version(state, version_id):
    if version_id not in state["versions"]:
        raise ValueError("Choose an available soundtrack.")
    state["selected"] = version_id

