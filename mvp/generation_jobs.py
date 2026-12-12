"""One durable generation slot per authorized project. Only submit() can start audio."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from operations_alerts import notify

from firebase_admin import firestore
from google.api_core.exceptions import FailedPrecondition, GoogleAPICallError, NotFound

from cloud_storage import CloudStorageError, save_audio
from firebase_backend import BackendError, _clients, get_project
from mvp.generation_usage import daily_limit, daily_ref, utc_day
from mvp.audio import StableAudioError, fetch_audio_result, start_audio_generation
from audio_metadata import version_metadata
from mvp.prompts import validate_prompt
from mvp.provider_usage import observe


ACTIVE = {"submitting", "pending", "uncertain"}
CHECK_LEASE = timedelta(minutes=5)


class JobChanged(BackendError):
    """Another session has already acted on this version of the job."""


def read_job(session, project_id):
    get_project(session, project_id)  # Reverify the signed-in owner.
    _, db = _clients()
    ref = db.collection("projects").document(project_id).collection("generation").document("current")
    return ref.get()


def get_attempt(session, project_id, attempt_id):
    """Owner-checked handoff for version history, prompt revision and comparison."""
    project = get_project(session, project_id)
    if not isinstance(attempt_id, str) or len(attempt_id) != 32 or not all(c in "0123456789abcdef" for c in attempt_id):
        raise BackendError("Choose a valid generation attempt.")
    _, db = _clients()
    record = db.collection("generation_attempts").document(attempt_id).get().to_dict() or {}
    if record.get("project_id") != project_id or record.get("owner_id") != project["owner_id"]:
        raise BackendError("Generation not found in this project.")
    return record


def _reserve(db, slot, expected_time, job):
    limit = daily_limit()
    ledger = daily_ref(db, job["owner_id"], job["day"])
    attempt = db.collection("generation_attempts").document(job["attempt_id"])

    @firestore.transactional
    def reserve(tx):
        current = slot.get(transaction=tx)
        previous = current.to_dict() or {}
        if current.update_time != expected_time or previous.get("status") in ACTIVE:
            raise JobChanged("The generation changed in another session. Reload its status.")
        if limit is not None:
            usage = ledger.get(transaction=tx).to_dict() or {}
            if usage.get("used", 0) >= limit:
                raise BackendError("Your daily generation limit is reached. Your allowance resets at 00:00 UTC.")
        tx.set(ledger, {"owner_id": job["owner_id"], "day": job["day"],
                        "used": firestore.Increment(1)}, merge=True)
        tx.set(slot, job)
        tx.create(attempt, dict(job, updated_at=firestore.SERVER_TIMESTAMP))
    reserve(db.transaction())


def _write(snapshot, fields):
    """Commit the current slot, attempt history, and any quota refund together."""
    _, db = _clients()
    job = snapshot.to_dict()
    batch = db.batch()
    batch.update(snapshot.reference, fields, option=db.write_option(last_update_time=snapshot.update_time))
    if job.get("day"):  # Before quotas, existing pending slots had no ledger or attempt record.
        attempt = db.collection("generation_attempts").document(job["attempt_id"])
        batch.update(attempt, dict(fields, updated_at=firestore.SERVER_TIMESTAMP))
        if fields.get("charged") is False and job["charged"]:
            batch.update(daily_ref(db, job["owner_id"], job["day"]), {"used": firestore.Increment(-1)})
    try:
        written_at = batch.commit()[0].update_time
    except (FailedPrecondition, NotFound):
        raise JobChanged("The generation changed in another session. Reload its status.") from None
    issue = fields.get("issue")
    if issue and issue != job.get("issue"):
        notify(f"SceneSound generation: {issue}. Attempt {job.get('attempt_id', 'unknown')}.")
    return written_at


def _current(session, project_id, expected_time):
    snapshot = read_job(session, project_id)
    if snapshot.update_time != expected_time:
        raise JobChanged("Reload the current generation before continuing.")
    return snapshot


def submit(session, project_id, expected_time, prompt, duration, signature, api_key,
           *, parent_version_id=None, feedback=""):
    project = get_project(session, project_id)  # Uses require_user and checks the project's owner.
    validation = validate_prompt(prompt, duration)
    if not validation['valid']:
        raise ValueError(' '.join(validation['errors']))
    if (not isinstance(signature, (tuple, list)) or len(signature) != 4
            or any(not isinstance(item, str) for item in signature[:3])
            or signature[3] != duration):
        raise ValueError('Use matching scene, mood, audio type and duration details.')
    _, db = _clients()
    slot = db.collection("projects").document(project_id).collection("generation").document("current")
    if not isinstance(feedback, str) or len(feedback) > 10000:
        raise ValueError("Keep revision feedback under 10,000 characters.")
    if parent_version_id is not None and (not isinstance(parent_version_id, str) or len(parent_version_id) > 200):
        raise ValueError("Choose a valid parent version.")
    job = {
        "attempt_id": uuid4().hex, "owner_id": project["owner_id"], "project_id": project_id,
        "day": utc_day(), "charged": True, "status": "submitting",
        "prompt": prompt, "duration": duration, "signature": list(signature),
        "feedback": feedback, "parent_version_id": parent_version_id,
        "started_at": firestore.SERVER_TIMESTAMP, "provider_id": None, "media_id": None,
        "message": "", "issue": "",
    }
    job["mood"] = str(signature[1]) if len(signature) > 1 else ""
    job["version_name"] = f"{job['mood'] + ' · ' if job['mood'] else ''}Take {job['attempt_id'][:6]}"
    # Validate the shared metadata contract before reserving quota or submitting.
    version_metadata(job)
    _reserve(db, slot, expected_time, job)
    reserved = slot.get()
    current = reserved.to_dict() or {}
    if current.get("attempt_id") != job["attempt_id"] or current.get("status") != "submitting":
        raise JobChanged("The generation changed before submission.")
    try:
        provider_id = start_audio_generation(prompt, duration, api_key)
    except (ValueError, StableAudioError) as error:
        rejected = isinstance(error, ValueError) or getattr(error, "status_code", None) in (
            400, 401, 402, 403, 404, 413, 422, 429,
        )
        try:
            _write(reserved, {"status": "failed" if rejected else "uncertain", "message": str(error),
                              "issue": "Submission rejected" if rejected else "Submission unconfirmed",
                              "charged": not rejected})
        finally:
            if isinstance(error, StableAudioError):
                observe(job, "Submission", "Rejected" if rejected else "Unconfirmed")
        return
    accepted = {"status": "pending", "provider_id": provider_id}
    try:
        _write(reserved, accepted)
    except (GoogleAPICallError, JobChanged):
        # A lost write acknowledgement is safe to reconcile. Only retry the
        # database update, and only while we still own this exact reservation.
        latest = reserved.reference.get()
        current = latest.to_dict() or {}
        if current.get("attempt_id") != job["attempt_id"]:
            raise JobChanged("Another generation is now selected.") from None
        if current.get("provider_id") == provider_id:
            return
        if current.get("status") != "submitting":
            raise JobChanged("The generation changed in another session.") from None
        _write(latest, accepted)
    finally:
        observe(job, "Submission", "Accepted")


def check_in_progress(job):
    until = job.get("check_until")
    return until is not None and until > datetime.now(timezone.utc)


def _claim_check(session, project_id, expected_time):
    snapshot = _current(session, project_id, expected_time)
    job = snapshot.to_dict() or {}
    if job.get("status") != "pending":
        raise JobChanged("Reload the current generation before checking it.")
    if check_in_progress(job):
        raise JobChanged("Another session is checking this generation. Refresh its status shortly.")

    # The same precondition protects both tabs racing on an unclaimed snapshot.
    # An abandoned lease expires. A replaced checker cannot finalize its old snapshot.
    written_at = _write(snapshot, {"check_until": datetime.now(timezone.utc) + CHECK_LEASE})
    claimed = snapshot.reference.get()
    if claimed.update_time != written_at:
        raise JobChanged("The generation changed in another session. Reload its status.")
    return claimed


def check(session, project_id, expected_time, api_key):
    """Reserve a single status check through provider lookup and private media save."""
    snapshot = _claim_check(session, project_id, expected_time)
    job = snapshot.to_dict()
    try:
        audio = fetch_audio_result(job["provider_id"], api_key)
        observe(job, "Status check", "Processing" if audio is None else "Audio received")
        if audio is None:
            _write(snapshot, {"check_until": None, "issue": ""})
            return None
        media_id = save_audio(session, project_id, audio, prompt=job["prompt"], duration=job["duration"],
                              metadata=version_metadata(job))
    except StableAudioError as error:
        observe(job, "Status check", "Lookup failed")
        fields = {"check_until": None, "issue": "Status check interrupted"}
        if error.status_code == 404:
            fields.update(status="failed", message=str(error), issue="Provider result unavailable")
        _write(snapshot, fields)
        raise
    except CloudStorageError:
        _write(snapshot, {"check_until": None, "issue": "Private audio save interrupted"})
        raise
    except ValueError:
        _write(snapshot, {"check_until": None, "issue": "Status check interrupted"})
        raise
    _write(snapshot, {"check_until": None, "status": "ready", "media_id": media_id, "issue": ""})
    return audio


def can_forget(job):
    if check_in_progress(job):
        return False
    if job.get("status") == "submitting":
        # Leave time for the in-flight POST to return its ID. A crashed submitter
        # stays blocked until the user explicitly acknowledges a possible charge.
        return job["started_at"] <= datetime.now(timezone.utc) - timedelta(minutes=2)
    return job.get("status") in ("pending", "uncertain")


def forget(session, project_id, expected_time):
    snapshot = _current(session, project_id, expected_time)
    if not can_forget(snapshot.to_dict() or {}):
        raise JobChanged("Reload the job before dismissing it.")
    _write(snapshot, {"status": "dismissed"})
