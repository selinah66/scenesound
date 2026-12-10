"""Project-scoped studio inputs, kept separate from page-widget lifetimes."""

KEY = "studio_inputs"
DEFAULTS = {
    "scene": "A rainy city alley at night with distant traffic.",
    "mood": "Tense", "audio_type": "Ambience", "duration": 10,
    "prompt": None, "chosen_ids": [], "video": None, "video_name": None,
    "upload_revision": 0,
}


def inputs(session, project_id):
    state = session.get(KEY)
    if state is None or state.get("project_id") != project_id:
        state = {**DEFAULTS, "chosen_ids": [], "project_id": project_id}
        # Only migrate legacy widget state on the first use, never across projects.
        if session.get(KEY) is None:
            for field in ("scene", "mood", "audio_type", "duration"):
                state[field] = session.get(f"{project_id}_{field}", state[field])
            state["prompt"] = session.get("prompt_draft")
        else:
            for key in ("matches", "prompt_draft", "chosen_ids"):
                session.pop(key, None)
        session[KEY] = state
    return state


def signature(state):
    return tuple(state[field] for field in ("scene", "mood", "audio_type", "duration"))


def change_field(session, project_id, field, value):
    state = inputs(session, project_id)
    if field not in ("scene", "mood", "audio_type", "duration"):
        raise ValueError("Choose a supported scene field.")
    if state[field] != value:
        state[field] = value
        state.update(prompt=None, chosen_ids=[])
        for key in ("matches", "prompt_draft", "chosen_ids"):
            session.pop(key, None)
    return state


def set_prompt(session, project_id, prompt):
    inputs(session, project_id)["prompt"] = prompt
    if prompt is None:
        session.pop("prompt_draft", None)
    else:
        session["prompt_draft"] = prompt


def set_video(session, project_id, data, filename):
    state = inputs(session, project_id)
    state.update(video=bytes(data) if data else None, video_name=filename if data else None)
    session.pop("uploaded_video_probe", None)


def clear_video(session, project_id):
    state = inputs(session, project_id)
    set_video(session, project_id, None, None)
    state["upload_revision"] += 1
