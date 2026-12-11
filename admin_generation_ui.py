"""A read-only dashboard for the currently verified app admin."""
from datetime import datetime, timezone

from google.api_core.exceptions import GoogleAPICallError
import streamlit as st

from firebase_backend import BackendError
from mvp.generation_usage import admin_report


def show_generation_dashboard(session):
    st.subheader("Generation dashboard")
    if st.button('Run readiness diagnostics', key='admin_readiness'):
        from health_checks import local_checks, service_checks
        try:
            checks = [*local_checks(), *service_checks(session)]
            st.dataframe(checks, hide_index=True)
            if all(row['ok'] for row in checks):
                st.success('Readiness checks passed. Live browser and generation checks are separate.')
            else:
                st.warning('One or more checks failed. See the list above.')
        except BackendError as error:
            st.error(str(error))
    try:
        report = admin_report(session)
    except BackendError as error:
        st.error(str(error))
        return
    except GoogleAPICallError:
        st.error("Generation activity could not be loaded. Try refreshing the dashboard.")
        return
    now = datetime.now(timezone.utc)
    active = report["active"]
    users = report["users"]
    left, middle, right = st.columns(3)
    left.metric("Active jobs", len(active))
    middle.metric("Generations today", sum(row["used"] for row in users))
    limit = report["limit"]
    if limit is None:
        right.metric("Daily limit", "Unlimited")
    else:
        right.metric("Users at limit", sum(row["used"] >= limit for row in users))
    st.caption(f"Usage for {report['day']} UTC")
    if users:
        st.dataframe([{"User ID": row["owner_id"], "Generations": row["used"]}
                      for row in sorted(users, key=lambda row: -row["used"])], hide_index=True)
    if active:
        st.write("Active jobs, oldest first")
        st.dataframe([
            {"Project ID": job["project_id"], "User ID": job["owner_id"], "Status": job["status"],
             "Waiting (min)": max(0, int((now - job["started_at"]).total_seconds() // 60)),
             "Issue": job.get("issue", "")}
            for job in sorted(active, key=lambda job: job["started_at"])
        ], hide_index=True)
    st.write("Recent attempts")
    if report["recent"]:
        st.dataframe([
            {"Updated (UTC)": job["updated_at"].isoformat(timespec="seconds"),
             "Attempt": job["attempt_id"], "User ID": job["owner_id"], "Project ID": job["project_id"],
             "Status": job["status"], "Counted in usage": job["charged"], "Issue": job.get("issue", "")}
            for job in report["recent"]
        ], hide_index=True)
    else:
        st.caption("No generation attempts have been recorded yet.")
    st.button("Refresh dashboard", key="refresh_generation_dashboard")
