"""Server-side quota policy and read-only operational reporting."""
from datetime import datetime, timezone
from hashlib import sha256
import os

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

import firebase_backend as backend


def daily_limit():
    """Return the optional deployment cap. None means unlimited."""
    value = os.environ.get("SCENESOUND_DAILY_GENERATION_LIMIT")
    if value is None:
        import streamlit as st
        try:
            value = st.secrets.get("SCENESOUND_DAILY_GENERATION_LIMIT")
        except FileNotFoundError:
            value = None
    if value is None:
        return 4
    if str(value).strip().lower() == "unlimited":
        return None
    try:
        limit = int(str(value))
        if limit < 0:
            raise ValueError
        return limit
    except (TypeError, ValueError):
        raise backend.BackendError("Set SCENESOUND_DAILY_GENERATION_LIMIT to 'unlimited' or a nonnegative whole number.") from None


def utc_day():
    return datetime.now(timezone.utc).date().isoformat()


def daily_ref(db, uid, day):
    user_key = sha256(uid.encode()).hexdigest()
    return db.collection("generation_daily_usage").document(f"{day}_{user_key}")


def user_allowance(session):
    uid = backend.require_user(session)["uid"]
    _, db = backend._clients()
    day = utc_day()
    record = daily_ref(db, uid, day).get().to_dict() or {}
    return {"day": day, "used": record.get("used", 0), "limit": daily_limit()}


def admin_report(session):
    """Verify the current role before every read of cross-project metadata."""
    backend.require_admin(session)
    _, db = backend._clients()
    limit = daily_limit()
    day = utc_day()
    attempts = db.collection("generation_attempts")
    columns = ["owner_id", "project_id", "status", "started_at", "updated_at", "issue", "charged"]
    recent = attempts.select(columns).order_by("updated_at", direction=firestore.Query.DESCENDING).limit(50)
    active = attempts.where(filter=FieldFilter("status", "in", ["pending", "submitting", "uncertain"]))
    daily = db.collection("generation_daily_usage").where(filter=FieldFilter("day", "==", day))
    return {
        "day": day, "limit": limit,
        "users": [doc.to_dict() for doc in daily.stream()],
        "active": [dict(doc.to_dict(), attempt_id=doc.id) for doc in active.select(columns).stream()],
        "recent": [dict(doc.to_dict(), attempt_id=doc.id) for doc in recent.stream()],
    }
