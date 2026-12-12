"""Meter Stable Audio requests independently of the generation allowance."""
from datetime import datetime, timezone
import logging
import os
import re
from uuid import uuid4

from firebase_admin import firestore
from google.api_core.exceptions import FailedPrecondition
from google.cloud.firestore_v1.base_query import FieldFilter
from google.cloud.firestore_v1 import LastUpdateOption
import requests

import firebase_backend as backend
from operations_alerts import github_issue_destination

EVENTS = "provider_usage_events"
# Published Stable Audio 3 text-to-audio price. Snapshot the estimate on first audio receipt.
SUCCESS_CREDITS = 8
log = logging.getLogger(__name__)


def record_call(job, operation, outcome):
    """Store one observed HTTP call; even a repeated download costs only one generation."""
    _, db = backend._clients()
    event = db.collection(EVENTS).document(uuid4().hex)
    completion = db.collection("provider_usage_completions").document(job["attempt_id"])
    now = datetime.now(timezone.utc)
    row = {"attempt_id": job["attempt_id"], "project_id": job["project_id"], "owner_id": job["owner_id"],
           "operation": operation, "outcome": outcome, "duration": job["duration"], "timestamp": now,
           "day": now.date().isoformat(), "tokens": None, "estimated_credits": None, "delivery": "pending"}

    @firestore.transactional
    def save(tx):
        existing = event.get(transaction=tx)
        if existing.exists:
            return
        data = row.copy()
        if outcome == "Audio received":
            if completion.get(transaction=tx).exists:
                data["estimated_credits"] = 0
            else:
                data["estimated_credits"] = SUCCESS_CREDITS
                tx.create(completion, {"event_id": event.id})
        elif outcome == "Rejected":
            data["estimated_credits"] = 0
        tx.create(event, data)

    save(db.transaction())
    deliver(event)


def observe(job, operation, outcome):
    # Telemetry must never turn a successful provider POST into a retry.
    try:
        record_call(job, operation, outcome)
    except Exception:
        # A client library or telemetry outage must not interrupt the generation lifecycle.
        log.exception("Could not persist or deliver Stable Audio usage")


def _destination():
    return github_issue_destination(os.getenv("SCENESOUND_USAGE_GITHUB_ISSUE"),
                                    os.getenv("SCENESOUND_USAGE_GITHUB_TOKEN"))


def deliver(event):
    destination = _destination()
    if not destination:
        return
    snapshot = event.get()
    row = snapshot.to_dict() or {}
    if row.get("delivery") not in {"pending", "failed"}:
        return
    # Concurrent senders cannot post the same event. If GitHub may already have
    # accepted a comment, leave it for reconciliation instead of posting again.
    try:
        event.update({"delivery": "sending"},
                     option=LastUpdateOption(snapshot.update_time))
    except FailedPrecondition:
        return
    credits = row["estimated_credits"]
    units = f"{credits} estimated credits" if credits is not None else "generation cost unconfirmed"
    body = (f"Stable Audio 3 · {row['operation']} · {row['outcome']} · {row['duration']}s requested\n\n"
            f"1 API call · {units} · tokens unavailable\n\nUsage event `{event.id}`")
    url, token = destination
    try:
        response = requests.post(url, headers={"Authorization": f"Bearer {token}"},
                                 json={"body": body}, timeout=(3, 5), allow_redirects=False)
        if response.status_code == 201:
            state = "sent"
        elif response.status_code in {401, 403, 404, 422, 429}:
            state = "failed"
        else:
            state = "unconfirmed"
    except requests.RequestException:
        state = "unconfirmed"
    event.update({"delivery": state})


def usage_report(session, day, *, start_day=None):
    backend.require_admin(session)
    _, db = backend._clients()
    events = db.collection(EVENTS)
    if start_day is None or start_day == day:
        query = events.where(filter=FieldFilter("day", "==", day))
    else:
        query = events.where(filter=FieldFilter("day", ">=", start_day)).where(filter=FieldFilter("day", "<=", day))
    rows = [dict(doc.to_dict(), event_id=doc.id) for doc in query.stream()]
    return sorted(rows, key=lambda row: row["timestamp"], reverse=True)


def retry_delivery(session, event_ids):
    backend.require_admin(session)
    if not _destination():
        raise backend.BackendError("Configure the GitHub usage issue and token on the web service.")
    _, db = backend._clients()
    if len(event_ids) > 10 or any(not re.fullmatch(r"[a-f0-9]{32}", key) for key in event_ids):
        raise backend.BackendError("Select up to ten recorded usage events.")
    for event_id in event_ids:
        deliver(db.collection(EVENTS).document(event_id))
