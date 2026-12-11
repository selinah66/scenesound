"""Streamlit controls for the current project's durable generation."""
import streamlit as st
from google.api_core.exceptions import GoogleAPICallError

from audio_metadata import version_metadata
from cloud_storage import load_media
from firebase_backend import BackendError
from mvp import generation_jobs as jobs
from mvp.audio import StableAudioError
from mvp.generation_usage import user_allowance
from mvp.prompts import validate_prompt


def _api_key():
    try:
        return st.secrets["STABILITY_API_KEY"]
    except (FileNotFoundError, KeyError):
        raise BackendError("Set STABILITY_API_KEY in Streamlit Secrets to generate or check audio.") from None


def _result(job, audio, saved=None):
    """Keep saved version names as well as the generation's revision lineage."""
    result = {
        "prompt": job["prompt"], "duration": job["duration"], "signature": tuple(job["signature"]),
        "generation_id": job["provider_id"], "data": audio, "filename": "scenesound_generated.mp3",
        "mime": "audio/mpeg", "source": "generated",
        **version_metadata(job),
    }
    for field in ("parent_version_id", "feedback"):
        if job.get(field):
            result[field] = job[field]
    if job.get('project_id'):
        result['project_id'] = job['project_id']
    if saved:
        # A saved name may have been edited after this job completed.
        result.update(version_metadata(saved))
        result["id"] = saved["id"]
    elif job.get("media_id"):
        result["id"] = job["media_id"]
    return result


def _completed_job(original, latest):
    if (latest.get('attempt_id') != original.get('attempt_id')
            or latest.get('provider_id') != original.get('provider_id')
            or latest.get('status') != 'ready'):
        return original
    return latest


def generation_controls(project, prompt, duration, signature, *, parent_version_id=None, feedback="", generate_label="Generate audio"):
    session = st.session_state["firebase_session"]
    project_id = project["id"]
    try:
        snapshot = jobs.read_job(session, project_id)
        job = snapshot.to_dict() or {}
        status = job.get("status")
        revision = job.get("attempt_id", "first")
        widget_key = f"{project_id}_{revision}"
        allowance = user_allowance(session)
        limit = allowance["limit"]
        exhausted = limit is not None and allowance["used"] >= limit
        if limit is None:
            st.caption(f"Generations today (UTC): {allowance['used']}")
        else:
            st.caption(f"Daily generations: {allowance['used']} of {limit} used · resets at 00:00 UTC")
        validation = validate_prompt(prompt, duration) if prompt is not None else {"valid": False, "errors": [], "warnings": []}
        if prompt is not None:
            for err in validation["errors"]:
                st.error(err)
            for warning in validation.get("warnings", []):
                st.warning(warning)
        if prompt is not None and st.button(
            generate_label, type="primary", key=f"generate_{widget_key}",
            disabled=exhausted or status in jobs.ACTIVE or not validation["valid"],
        ):
            with st.spinner("Sending your prompt to Stable Audio…"):
                jobs.submit(session, project_id, snapshot.update_time, prompt, duration, signature, _api_key(),
                            parent_version_id=parent_version_id, feedback=feedback)
            st.rerun()

        if status == "pending" and jobs.check_in_progress(job):
            st.info("Another session is checking this generation. Refresh to see the saved result.")
            st.button("Refresh job status", key=f"refresh_{widget_key}")
        elif status == "pending":
            st.info("Your project has a pending generation. You can come back and check this same request.")
            st.caption(f"Submitted prompt ({job['duration']} seconds): {job['prompt']}")
            if st.button("Check generation status", key=f"check_{widget_key}"):
                with st.spinner("Checking your generation…"):
                    audio = jobs.check(session, project_id, snapshot.update_time, _api_key())
                if audio is None:
                    st.info("Still generating. Check again shortly.")
                else:
                    completed_job = jobs.read_job(session, project_id).to_dict() or job
                    # Another browser may have started the next request after
                    # check() saved this result. Never relabel its audio.
                    completed_job = _completed_job(job, completed_job)
                    st.session_state["audio_result"] = _result(completed_job, audio)
                    st.session_state.pop("saved_media_index", None)
                    st.rerun()
        elif status in ("submitting", "uncertain"):
            st.warning(job.get("message") or "Submission is reserved. A provider ID has not yet been confirmed.")
            st.button("Refresh job status", key=f"refresh_{widget_key}")
        elif status == "failed":
            st.error(job["message"])
        elif status == "ready":
            current = st.session_state.get("audio_result") or {}
            if current.get("generation_id") != job["provider_id"]:
                st.success("Your completed generation is saved in this project.")
                if st.button("Open completed audio", key=f"open_{widget_key}"):
                    saved = load_media(session, project_id, job["media_id"])
                    st.session_state["audio_result"] = _result(job, saved["data"], saved)

        if jobs.can_forget(job):
            with st.expander("Trouble retrieving this request?"):
                st.warning("Forgetting stops tracking this request. It may still run and use credits. A new generation can incur a second charge.")
                if st.button("Forget pending request", key=f"forget_{widget_key}"):
                    jobs.forget(session, project_id, snapshot.update_time)
                    st.rerun()
    except (BackendError, StableAudioError, ValueError) as error:
        st.warning(str(error))
    except GoogleAPICallError:
        st.error("The project job could not be confirmed. Reopen the project to check its saved status before trying again.")
