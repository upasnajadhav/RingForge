"""Screen 1: Dashboard."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from core.audit import load_audit_entries
from core.models import APP_TAGLINE, COMPETITION_LABEL, format_duration
from ui.components import hero_banner, info_card, kpi_card, nav_button, status_pill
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
    wf = store.get_active_workflow()
    discovery, assignments, err = inspect_active_workspace()
    counts = compute_summary_counts(assignments)
    ctx = get_active_paths_and_policy(discovery)
    history = store.get_execution_history()
    last_run = history[0] if history else None

    hero_banner(
        kicker=COMPETITION_LABEL,
        title=f"Welcome to RingForge — {APP_TAGLINE}",
        subtitle=(
            f"Active Ring: {wf.get('name')} (v{wf.get('version')}) · "
            f"Workspace: {ws} · Build portable, adaptive, permission-controlled agentic workflows."
        ),
        show_lifecycle=True,
    )

    if err:
        st.error(f"Could not inspect workspace '{ws}': {err}")
        nav_button("File Discovery", "Open File Discovery to Connect a Workspace", "dash_fix_ws", "primary")
        return

    # KPI Row
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        kpi_card("Total Assignments", counts["total"], f"{discovery['total_files']} files scanned", "#4F46E5")
    with c2:
        kpi_card("Completed", counts["completed"], "Excluded from overdue", "#059669")
    with c3:
        kpi_card("Upcoming", counts["upcoming"], "Due today or later", "#2563EB")
    with c4:
        kpi_card("Overdue", counts["overdue"], "Past due & incomplete", "#DC2626")
    with c5:
        kpi_card("Unconfirmed", counts["unconfirmed"], f"{counts['pending_review']} need review", "#D97706")

    st.write("")

    # Quick Actions
    st.markdown("#### Quick Actions")
    qa1, qa2, qa3, qa4 = st.columns(4)
    with qa1:
        nav_button("File Discovery", "🔍 Inspect Files", "dash_qa_disc")
    with qa2:
        label = (
            f"🗓️ Review Deadlines ({counts['pending_review']})"
            if counts["pending_review"]
            else "🗓️ Review Deadlines"
        )
        nav_button("Deadline Review", label, "dash_qa_dead", "primary" if counts["pending_review"] else "secondary")
    with qa3:
        nav_button("Execution", "🚀 Run Workflow", "dash_qa_exec", "secondary" if counts["pending_review"] else "primary")
    with qa4:
        nav_button("Import & Export", "📦 Package / Import Ring", "dash_qa_pkg")

    st.write("")

    left, right = st.columns([1.35, 1])

    with left:
        st.markdown("#### Assignment Status Breakdown")
        chart_df = pd.DataFrame([
            {"Status": "Completed", "Count": counts["completed"]},
            {"Status": "Upcoming", "Count": counts["upcoming"]},
            {"Status": "Overdue", "Count": counts["overdue"]},
            {"Status": "Unconfirmed", "Count": counts["unconfirmed"]},
        ])
        chart = (
            alt.Chart(chart_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=48)
            .encode(
                x=alt.X("Status:N", sort=["Completed", "Upcoming", "Overdue", "Unconfirmed"], title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Count:Q", title="Assignments", axis=alt.Axis(tickMinStep=1)),
                color=alt.Color(
                    "Status:N",
                    scale=alt.Scale(
                        domain=["Completed", "Upcoming", "Overdue", "Unconfirmed"],
                        range=["#059669", "#2563EB", "#DC2626", "#D97706"],
                    ),
                    legend=None,
                ),
                tooltip=["Status", "Count"],
            )
            .properties(height=250)
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#E2E8F0")
        )
        st.altair_chart(chart, width="stretch")

        # Manual vs Automated Time Comparison
        st.markdown("#### Workflow Efficiency")
        if last_run:
            auto_s = float(last_run.get("duration_seconds", 0.0))
            manual_s = float(last_run.get("manual_estimate_seconds", 0.0))
            saved_s = max(0.0, manual_s - auto_s)
            speedup = (manual_s / auto_s) if auto_s > 0 else 0
            info_card(
                "Measured Run vs. Estimated Manual Effort",
                f"Latest automated execution completed in <b>{format_duration(auto_s)}</b> "
                f"({last_run.get('timestamp')}). Estimated manual effort for reading files, "
                f"verifying deadlines, and building a styled PDF is <b>{format_duration(manual_s)}</b> "
                f"— saving approximately <b>{format_duration(saved_s)}</b> ({speedup:.0f}× faster).<br/>"
                f"<span style='font-size:0.74rem;color:#94A3B8;'>Note: Manual effort is a transparent heuristic estimate; automated time is measured with perf_counter().</span>",
                badge_text="MEASURED",
            )
        else:
            info_card(
                "Manual vs. Automated Time Comparison",
                "Run the workflow from the <b>Execution</b> screen to capture a real measured runtime "
                "and compare it against estimated manual effort.",
                badge_text="PENDING",
            )

    with right:
        st.markdown("#### Active Workflow Status")
        report_exists = ctx["paths"]["report_path"].exists()
        layout_label = "Adapted layout detected" if discovery["adapted_layout"] else "Standard layout"
        badge = "APPROVAL REQUIRED" if counts["pending_review"] else "ACTIVE"
        info_card(
            wf.get("name", "Ring"),
            f"<b>Version:</b> v{wf.get('version')} &nbsp;·&nbsp; <b>Source:</b> {wf.get('source', 'built-in')}<br/>"
            f"<b>Layout:</b> {layout_label}<br/>"
            f"<b>Output target:</b> <code>{ctx['paths']['report_rel_path']}</code><br/>"
            f"<b>Existing report:</b> {'Yes (backup before overwrite)' if report_exists else 'None yet'}<br/>"
            f"<b>Total runs recorded:</b> {wf.get('run_count', 0)}",
            badge_text=badge,
        )

        st.markdown("#### Recent Audit Activity")
        recent = load_audit_entries()[:6]
        if recent:
            for rec in recent:
                st.markdown(
                    f"""
                    <div class="rf-step-row" style="padding:0.5rem 0.75rem;">
                        <div style="min-width:0;">
                            <div class="rf-step-title" style="font-size:0.82rem;">{rec.get('action')}</div>
                            <div class="rf-step-detail" style="font-size:0.73rem;">{rec.get('timestamp')} · {rec.get('explanation', '')[:78]}</div>
                        </div>
                        <div style="margin-left:8px;flex-shrink:0;">{status_pill(rec.get('status', 'INFO'))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            nav_button("Audit", "Open Full Audit Log →", "dash_open_audit")
        else:
            st.info("No audit activity recorded yet.")
