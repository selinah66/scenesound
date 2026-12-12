"""Dashboard and account controls for the currently verified app admin."""
from datetime import datetime, timezone

from google.api_core.exceptions import GoogleAPICallError
import streamlit as st

from firebase_backend import (
    BackendError,
    list_admin_audit_logs,
    list_users_for_admin,
    set_user_disabled,
    set_user_role,
)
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

    st.divider()
    st.subheader("Account management")
    if admin_notice := st.session_state.pop("_admin_account_notice", None):
        st.success(admin_notice)
    if admin_error := st.session_state.pop("_admin_account_error", None):
        st.error(admin_error)
    try:
        accounts = list_users_for_admin(session)
    except BackendError as error:
        st.error(str(error))
        return
    except GoogleAPICallError:
        st.error("User accounts could not be loaded.")
        return

    if accounts:
        st.dataframe([
            {
                "User ID": row["uid"],
                "Email": row["email"] or "—",
                "Display name": row["display_name"] or "—",
                "Role": row["role"],
                "Status": "Disabled" if row["disabled"] else "Active",
            }
            for row in sorted(accounts, key=lambda item: (item["role"] != "admin", item["email"] or item["uid"]))
        ], hide_index=True)

        current_uid = st.session_state.get("firebase_user_id")
        manageable = [row for row in accounts if row["uid"] != current_uid]
        if manageable:
            lookup = {row["uid"]: row for row in manageable}
            target_uid = st.selectbox(
                "Select user to manage",
                list(lookup),
                format_func=lambda uid: f"{lookup[uid]['email'] or uid} ({lookup[uid]['role']}, {'disabled' if lookup[uid]['disabled'] else 'active'})",
                key="admin_manage_target_uid",
            )
            selected = lookup[target_uid]
            role_col, status_col = st.columns(2)
            with role_col:
                next_role = st.selectbox(
                    "Role",
                    ["client", "admin"],
                    index=0 if selected["role"] == "client" else 1,
                    key="admin_manage_role_choice",
                )
                if st.button("Update role", key="admin_update_role_btn"):
                    try:
                        set_user_role(session, target_uid, next_role)
                    except BackendError as error:
                        st.session_state["_admin_account_error"] = str(error)
                    else:
                        st.session_state["_admin_account_notice"] = f"Updated role for {selected['email'] or target_uid} to {next_role}."
                    st.rerun()
            with status_col:
                next_disabled = not selected["disabled"]
                action_label = "Disable account" if next_disabled else "Enable account"
                st.caption("Disabling immediately blocks sign-in and revokes active sessions.")
                if st.button(action_label, key="admin_toggle_disabled_btn"):
                    try:
                        set_user_disabled(session, target_uid, next_disabled)
                    except BackendError as error:
                        st.session_state["_admin_account_error"] = str(error)
                    else:
                        state_label = "disabled" if next_disabled else "enabled"
                        st.session_state["_admin_account_notice"] = f"Account {selected['email'] or target_uid} is now {state_label}."
                    st.rerun()
        else:
            st.caption("No other user accounts exist yet.")
    else:
        st.caption("No user profiles have been created yet.")

    with st.expander("Admin audit log"):
        try:
            logs = list_admin_audit_logs(session)
        except (BackendError, GoogleAPICallError):
            st.caption("Audit log unavailable.")
        else:
            if logs:
                st.dataframe([
                    {
                        "When": log["created_at"].isoformat(timespec="seconds") if hasattr(log.get("created_at"), "isoformat") else str(log.get("created_at") or "—"),
                        "Actor": log.get("actor_uid", ""),
                        "Action": log.get("action", ""),
                        "Target": log.get("target_uid", ""),
                    }
                    for log in logs
                ], hide_index=True)
            else:
                st.caption("No admin actions recorded yet.")
