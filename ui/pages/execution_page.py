"""Screen 7: Workflow Execution."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.audit import log_action
from core.executor import run_workflow
from core.models import format_duration
from ui.components import kpi_card, nav_button, page_header, status_pill, step_row
from ui.context import (
    compute_summary_counts,
    get_active_paths_and_policy,
    get_store,
    get_workspace_path,
    inspect_active_workspace,
)


def render() -> None:
    store = get_store()
    ws = get_workspace_path()
    discovery, assignments, err = inspect_active_workspace()
    ctx = get_active_paths_and_policy(discovery)
    wf = ctx["workflow"]
    paths = ctx["paths"]
    counts = compute_summary_counts(assignments)

    page_header(
        "Execute Workflow",
        "Run the active Ring end-to-end with pre-flight checks, permission approval, automatic backup, and progress tracking.",
        badge=wf.get("name", "Ring"),
    )

    if err:
        st.error(f"Workspace error: {err}")
        return

    report_path = paths["report_path"]
    report_exists = report_path.exists()

    # Pre-flight Readiness Checklist
    st.markdown("#### Pre-Flight Checklist")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f'<div class="rf-card"><div class="rf-card-title">1. Workspace Connected</div>'
            f'<div class="rf-card-meta"><code>{ws}</code> · {discovery["total_files"]} files<br/>{status_pill("ALLOWED")}</div></div>',
            unsafe_allow_html=True,
        )
    with c2:
        dl_badge = "APPROVAL REQUIRED" if counts["pending_review"] else "DONE"
        st.markdown(
            f'<div class="rf-card"><div class="rf-card-title">2. Deadlines Reviewed</div>'
            f'<div class="rf-card-meta">{counts["pending_review"]} pending review item(s)<br/>{status_pill(dl_badge)}</div></div>',
            unsafe_allow_html=True,
        )
    with c3:
        ov_badge = "APPROVAL REQUIRED" if report_exists else "READY"
        st.markdown(
            f'<div class="rf-card"><div class="rf-card-title">3. Output Permission</div>'
            f'<div class="rf-card-meta"><code>{paths["report_rel_path"]}</code><br/>{status_pill(ov_badge)}</div></div>',
            unsafe_allow_html=True,
        )

    if counts["pending_review"]:
        st.warning(
            f"{counts['pending_review']} assignment(s) still require deadline review before execution."
        )
        nav_button("Deadline Review", "Go to Deadline Review →", "exec_to_dl", "primary")
        st.write("")

    # Overwrite approval control
    overwrite_approved = False
    if report_exists:
        st.warning(
            f"An existing report was found at `{paths['report_rel_path']}`. "
            "Explicit approval is required to overwrite it (an automatic timestamped backup will be saved first)."
        )
        overwrite_approved = st.checkbox(
            "I approve overwriting the existing report and creating an automatic backup first.",
            key="exec_overwrite_approve",
        )
        st.session_state["overwrite_approved_global"] = overwrite_approved
    else:
        st.session_state["overwrite_approved_global"] = False
        st.info(f"No report exists yet at `{paths['report_rel_path']}`. Ready to generate a fresh PDF.")

    run_col, deny_col = st.columns([2, 1])
    with run_col:
        run_clicked = st.button("🚀 Execute Workflow End-to-End", type="primary", width="stretch")
    with deny_col:
        if report_exists:
            deny_clicked = st.button("Test Blocked Overwrite", width="stretch")
        else:
            deny_clicked = False

    if deny_clicked:
        log_action(
            "Overwrite",
            str(report_path),
            "BLOCKED",
            "User explicitly declined overwrite approval during execution.",
            permission_decision="DENIED",
            workflow_name=wf.get("name"),
        )
        st.error("🛑 Overwrite blocked — user approval was denied and recorded in the Audit Log.")

    if run_clicked:
        progress_bar = st.progress(0, text="Starting workflow...")
        live_status = st.empty()

        def on_progress(idx: int, total: int, title: str, status: str, detail: str) -> None:
            progress_bar.progress(int((idx / total) * 100), text=f"Step {idx}/{total}: {title}")
            live_status.info(f"**{title}** ({status}): {detail}")

        result = run_workflow(
            workspace_path=ws,
            workflow=wf,
            state_store=store,
            overwrite_approved=overwrite_approved,
            output_folder_override=ctx["output_folder"],
            preferred_tracker=store.get_preferred_tracker(ws),
            progress_callback=on_progress,
        )
        st.session_state["last_execution_result"] = result
        live_status.empty()

    # Show latest result
    result = st.session_state.get("last_execution_result")
    if result:
        st.divider()
        st.markdown("#### Execution Summary")
        if result["success"]:
            st.success(
                f"Workflow completed in **{format_duration(result['duration_seconds'])}** "
                f"(estimated manual effort: {format_duration(result['manual_estimate_seconds'])})."
            )
            rc = result["counts"]
            k1, k2, k3, k4, k5 = st.columns(5)
            with k1:
                kpi_card("Total", rc.get("total", 0), "Included in PDF", "#4F46E5")
            with k2:
                kpi_card("Completed", rc.get("completed", 0), "Done", "#059669")
            with k3:
                kpi_card("Upcoming", rc.get("upcoming", 0), "On track", "#2563EB")
            with k4:
                kpi_card("Overdue", rc.get("overdue", 0), "Action needed", "#DC2626")
            with k5:
                kpi_card("Unconfirmed", rc.get("unconfirmed", 0), "Flagged", "#D97706")

            st.write("")
            rp = result.get("report_path")
            if rp:
                from pathlib import Path
                p = Path(rp)
                if p.exists():
                    with p.open("rb") as fh:
                        st.download_button(
                            f"⬇️ Download Generated PDF ({p.name})",
                            data=fh.read(),
                            file_name=p.name,
                            mime="application/pdf",
                            type="primary",
                        )
        else:
            st.error(f"Execution stopped ({result['status']}): {result['error']}")

        st.markdown("#### Step-by-Step Trace")
        for idx, step in enumerate(result.get("steps", []), start=1):
            step_row(idx, step["step"], step["status"], step["detail"])

    # Execution History
    history = store.get_execution_history()
    if history:
        st.divider()
        st.markdown("#### Persistent Run History")
        hdf = pd.DataFrame([
            {
                "Timestamp": h.get("timestamp"),
                "Workflow": h.get("workflow_name"),
                "Workspace": h.get("workspace"),
                "Status": h.get("status"),
                "Assignments": h.get("counts", {}).get("total", 0),
                "Overdue": h.get("counts", {}).get("overdue", 0),
                "Runtime": format_duration(float(h.get("duration_seconds", 0))),
                "Est. Manual": format_duration(float(h.get("manual_estimate_seconds", 0))),
            }
            for h in history[:20]
        ])
        st.dataframe(hdf, width="stretch", hide_index=True)
