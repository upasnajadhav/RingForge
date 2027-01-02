"""Screen 5: Deadline Review & Validation (Scenarios A–H with persistent confirmations)."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from core.audit import log_action
from core.planner import validate_date_input
from core.report_generator import classify_assignment
from ui.components import kpi_card, page_header
from ui.context import get_store, get_workspace_path, inspect_active_workspace


def render() -> None:
    store = get_store()
    ws = get_workspace_path()
    wf_name = store.get_active_workflow().get("name", "RingForge")

    page_header(
        "Deadline Review & Validation",
        "Verify extracted deadlines, resolve conflicts or missing dates, and persist every decision across restarts.",
    )

    discovery, assignments, err = inspect_active_workspace()
    if err:
        st.error(err)
        return

    if not assignments:
        st.info("No structured assignments were found in the connected workspace.")
        return

    today = date.today()
    pending = [a for a in assignments if a.get("deadline_issue") and not a.get("deadline_confirmed")]
    confirmed_issues = [a for a in assignments if a.get("deadline_issue") and a.get("deadline_confirmed")]
    unresolved_kept = [a for a in assignments if a.get("deadline_unresolved")]
    overdue_count = sum(1 for a in assignments if classify_assignment(a, today) == "OVERDUE")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_card("Pending Review", len(pending), "Must resolve before run", "#DC2626" if pending else "#059669")
    with k2:
        kpi_card("Confirmed Fixes", len(confirmed_issues), "Saved persistently", "#4F46E5")
    with k3:
        kpi_card("Left Unconfirmed", len(unresolved_kept), "Explicitly flagged", "#D97706")
    with k4:
        kpi_card("Currently Overdue", overdue_count, f"As of {today.isoformat()}", "#DC2626" if overdue_count else "#059669")

    st.write("")

    if pending:
        st.warning(f"**{len(pending)} deadline(s)** require your explicit confirmation before execution.")
    else:
        st.success("All detected deadline issues have been reviewed and saved persistently.")

    # Overview Table
    st.markdown("#### All Extracted Assignments")
    overview_df = pd.DataFrame([
        {
            "Assignment": a["name"],
            "Folder": a["folder"],
            "Status": a["status"],
            "Report Class": classify_assignment(a, today),
            "Deadline": a["due_date"],
            "File Date": a["text_deadline"],
            "CSV Date": a["csv_deadline"],
            "Source": a["deadline_source"],
            "Reviewed": "Yes" if a["deadline_confirmed"] else "Action Needed",
        }
        for a in assignments
    ])
    st.dataframe(overview_df, width="stretch", hide_index=True)

    # Review Cards
    st.markdown("#### Review Queue & Persisted Decisions")

    issue_items = [a for a in assignments if a.get("deadline_issue") or a.get("status_warning")]
    if not issue_items:
        st.success("Every assignment has a clean, consistent deadline and status.")
        return

    for idx, item in enumerate(issue_items):
        key = item["key"]
        issue = item.get("deadline_issue", "")
        is_confirmed = bool(item.get("deadline_confirmed"))

        if issue and not is_confirmed:
            header = f"⚠️ Action Required: {item['name']} ({issue.replace('_', ' ').title()})"
            expanded = True
        elif item.get("deadline_unresolved"):
            header = f"🟠 {item['name']} — Explicitly Left Unconfirmed"
            expanded = False
        elif issue and is_confirmed:
            header = f"✅ {item['name']} — Confirmed ({item['due_date']})"
            expanded = False
        else:
            header = f"ℹ️ {item['name']} — Status Notice"
            expanded = False

        with st.expander(header, expanded=expanded):
            d1, d2, d3 = st.columns(3)
            d1.markdown(f"**Assignment file:** `{item['relative_path']}`\n\nFile Due Date: **{item['text_deadline']}**")
            d2.markdown(f"**Tracker source:** `{item['csv_source_file']}`\n\nTracker Date: **{item['csv_deadline']}**")
            d3.markdown(f"**Current Resolution:**\n\n**{item['due_date']}** ({item['deadline_source']})")

            if item.get("deadline_warning"):
                st.warning(item["deadline_warning"])
            if item.get("status_warning"):
                st.info(item["status_warning"])

            if issue or item.get("status_issue") == "conflict":
                if issue == "conflict":
                    options = [
                        "Use assignment file date",
                        "Use tracker CSV date",
                        "Enter a different date",
                        "Leave unconfirmed",
                    ]
                elif issue == "missing_recovered":
                    options = [
                        "Use suggested tracker CSV date",
                        "Enter a different date",
                        "Leave unconfirmed",
                    ]
                elif issue == "ambiguous_tracker":
                    options = [
                        f"Use {cand['date']} ({cand['source']})"
                        for cand in item.get("csv_candidates", [])
                    ] + ["Enter a different date", "Leave unconfirmed"]
                elif issue:
                    options = ["Enter a different date", "Leave unconfirmed"]
                else:
                    options = []

                with st.form(f"dl_form_{idx}_{key}"):
                    choice = ""
                    manual_date = ""
                    if options:
                        choice = st.selectbox("Choose how RingForge should handle this deadline", options)
                        manual_date = st.text_input(
                            "Custom deadline (YYYY-MM-DD or DD/MM/YYYY)",
                            placeholder="2027-01-15",
                        )

                    new_status = None
                    if item.get("status_issue") == "conflict":
                        status_opts = [
                            f"Keep file status: {item['text_status']}",
                            f"Use CSV status: {item['csv_status']}",
                            "Completed",
                            "In Progress",
                            "Pending",
                        ]
                        status_choice = st.selectbox("Resolve status conflict", status_opts)
                        if status_choice.startswith("Keep file status:"):
                            new_status = item["text_status"]
                        elif status_choice.startswith("Use CSV status:"):
                            new_status = item["csv_status"]
                        else:
                            new_status = status_choice

                    submit_col, reset_col = st.columns([2, 1])
                    submitted = submit_col.form_submit_button("💾 Confirm & Save Persistently", type="primary", width="stretch")
                    reset_btn = reset_col.form_submit_button("Reset Decision", width="stretch") if is_confirmed and issue else False

                if reset_btn:
                    store.clear_confirmed_deadline(ws, key, item["relative_path"])
                    log_action("Deadline Reset", item["file"], "SUCCESS", "Cleared persisted deadline confirmation.", permission_decision="APPROVED", workflow_name=wf_name)
                    st.rerun()

                if submitted:
                    unresolved = False
                    if not options:
                        resolved_date = item["due_date"]
                        source = item["deadline_source"]
                    elif choice == "Use assignment file date":
                        resolved_date = item["text_deadline"]
                        source = "User confirmed assignment file"
                    elif choice in ("Use tracker CSV date", "Use suggested tracker CSV date"):
                        resolved_date = item["csv_deadline"]
                        source = f"User confirmed {item['csv_source_file']}"
                    elif choice.startswith("Use ") and "(" in choice:
                        picked = choice[4:].rsplit(" (", 1)[0].strip()
                        valid, norm_val, err_msg = validate_date_input(picked)
                        if not valid:
                            st.error(err_msg)
                            st.stop()
                        resolved_date = norm_val
                        source = f"User selected tracker candidate ({picked})"
                    elif choice == "Enter a different date":
                        valid, norm_val, err_msg = validate_date_input(manual_date)
                        if not valid:
                            st.error(err_msg)
                            st.stop()
                        resolved_date = norm_val
                        source = "User entered custom deadline"
                    else:
                        resolved_date = "Unconfirmed"
                        source = "User chose to leave unconfirmed (unresolved)"
                        unresolved = True

                    store.save_confirmed_deadline(
                        ws, key, resolved_date, source,
                        unresolved=unresolved,
                        status=new_status,
                        relative_path=item["relative_path"],
                    )
                    log_action(
                        "Deadline Confirmation",
                        item["relative_path"],
                        "SUCCESS",
                        f"Deadline set to '{resolved_date}' ({source}). Persisted across restarts.",
                        permission_decision="APPROVED",
                        workflow_name=wf_name,
                    )
                    st.success(f"Saved decision for {item['name']}: {resolved_date}")
                    st.rerun()
