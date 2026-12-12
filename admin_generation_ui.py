"""Dashboard and account controls for the currently verified app admin."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from html import escape
from pathlib import Path
import re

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
from mvp.provider_usage import retry_delivery, usage_report


@lru_cache(maxsize=1)
def _chart_colors():
    # Vega draws to a canvas and needs resolved colors from the studio palette.
    css = (Path(__file__).parent / "static/tokens.css").read_text(encoding="utf-8")
    palette = dict(re.findall(r"--(color-[\w-]+):\s*(#[\da-fA-F]+)", css))
    return [palette["color-accent"], palette["color-ink"]]


def show_usage_charts(rows, start_day, end_day):
    hourly = start_day == end_day
    start = datetime.combine(start_day, datetime.min.time(), tzinfo=timezone.utc)
    axis = "Hour (UTC)" if hourly else "Date (UTC)"
    fmt = "%H:00" if hourly else "%Y-%m-%d"
    step = timedelta(hours=1) if hourly else timedelta(days=1)
    count = 24 if hourly else (end_day - start_day).days + 1
    buckets = {}
    for index in range(count):
        label = (start + index * step).strftime(fmt)
        buckets[label] = {axis: label, "Submissions": 0, "Status checks": 0, "Estimated credits": 0}
    for row in rows:
        bucket = buckets[row["timestamp"].astimezone(timezone.utc).strftime(fmt)]
        key = "Submissions" if row["operation"] == "Submission" else "Status checks"
        bucket[key] += 1
        bucket["Estimated credits"] += row["estimated_credits"] or 0

    activity, outcomes = st.columns([3, 2])
    with activity.container(key="usage_activity"):
        st.subheader("Usage over time")
        view = st.radio("Chart measure", ["API calls", "Estimated credits"], horizontal=True,
                        key="usage_chart_measure", label_visibility="collapsed")
        series = ["Submissions", "Status checks"] if view == "API calls" else ["Estimated credits"]
        peak = max(sum(bucket[name] for name in series) for bucket in buckets.values())
        st.vega_lite_chart(list(buckets.values()), {
            "mark": "bar",
            "transform": [{"fold": series, "as": ["Measure", "Count"]}],
            "encoding": {
                "x": {"field": axis, "type": "ordinal", "title": axis},
                "y": {"field": "Count", "type": "quantitative", "title": view, "stack": "zero",
                      "scale": {"domain": [0, max(1, peak)], "nice": True, "padding": 0},
                      "axis": {"tickMinStep": 1}},
                "color": {"field": "Measure", "type": "nominal",
                          "scale": {"domain": series, "range": _chart_colors()[:len(series)]},
                          "legend": {"orient": "bottom", "offset": 10, "title": None} if len(series) > 1 else None},
                "tooltip": [{"field": axis}, {"field": "Measure"}, {"field": "Count", "type": "quantitative"}],
            },
        }, width="stretch", height=320, alt=f"{view} by {axis.lower()} for the selected usage records.")
    with outcomes.container(key="usage_outcomes"):
        st.subheader("Provider responses")
        counts = Counter(row["outcome"] for row in rows)
        bars = []
        statuses = {"Audio received": "success", "Rejected": "error", "Lookup failed": "error",
                    "Unconfirmed": "warning"}
        for name, count in counts.most_common():
            bars.append(
                f'<li class="{statuses.get(name, "")}"><span>{escape(name)}</span><strong>{count}</strong>'
                f'<meter aria-label="{escape(name)} share of calls" min="0" max="{len(rows)}" '
                f'value="{count}">{count} of {len(rows)} calls</meter></li>'
            )
        st.html('<ul class="usage-outcome-bars" aria-label="API calls by outcome">' + "".join(bars) + "</ul>")


def show_api_usage(session):
    today = datetime.now(timezone.utc).date()
    with st.container(key="usage_filters"):
        dates, period, project = st.columns([1, 1, 1.4])
    day = dates.date_input("Ending date (UTC)", value=today, max_value=today, key="provider_usage_day")
    days = period.selectbox("Reporting window", [1, 7, 30], format_func=lambda n: f"{n} day" if n == 1 else f"{n} days",
                            key="provider_usage_window")
    start_day = day - timedelta(days=days - 1)
    try:
        rows = usage_report(session, day.isoformat(), start_day=start_day.isoformat())
    except (BackendError, GoogleAPICallError):
        st.error("Could not load API usage.")
        return
    if rows:
        projects = sorted({row["project_id"] for row in rows})
        selected = project.selectbox("Project", [None, *projects], format_func=lambda project: project or "All projects",
                                key="provider_usage_project")
        if selected:
            rows = [row for row in rows if row["project_id"] == selected]
    submissions = sum(row["operation"] == "Submission" for row in rows)
    credits = sum(row["estimated_credits"] or 0 for row in rows)
    with st.container(key="usage_totals"):
        cells = st.columns(6 if rows else 3)
        cells[0].metric("Estimated credits", credits)
        cells[1].metric("Submission calls", submissions)
        cells[2].metric("Status checks", len(rows) - submissions)
        if rows:
            finished = sum(row["outcome"] == "Audio received" and (row["estimated_credits"] or 0) > 0 for row in rows)
            sent = sum(row["delivery"] == "sent" for row in rows)
            cells[3].metric("Finished generations", finished, help="First audio receipts in the selected period.")
            cells[4].metric("Active users", len({row["owner_id"] for row in rows}))
            cells[5].metric("GitHub updates sent", f"{sent} / {len(rows)}")
    st.caption("Credits are estimated on first receipt of finished audio. Stable Audio does not report token counts.")
    if not rows:
        st.info("No recorded Stable Audio calls for this period.")
        return
    show_usage_charts(rows, start_day, day)
    st.subheader("Request history")
    st.dataframe([{
        "Time (UTC)": row["timestamp"].isoformat(timespec="seconds"), "Call": row["operation"],
        "Outcome": row["outcome"], "Requested seconds": row["duration"],
        "Estimated credits": row["estimated_credits"], "GitHub delivery": row["delivery"],
        "Project": row["project_id"], "User": row["owner_id"], "Attempt": row["attempt_id"],
        "Usage event": row["event_id"],
    } for row in rows], hide_index=True)
    retryable = [row["event_id"] for row in rows if row["delivery"] in {"pending", "failed"}]
    if retryable and st.button("Send pending GitHub updates (up to 10)", key="retry_usage_delivery"):
        try:
            retry_delivery(session, retryable[:10])
        except (BackendError, GoogleAPICallError) as error:
            st.error(str(error) if isinstance(error, BackendError) else "Could not update delivery records.")
        else:
            st.rerun()


def show_generation_dashboard(session):
    st.html('<h1 class="generation-title">Generation dashboard</h1>')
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
    show_api_usage(session)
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
