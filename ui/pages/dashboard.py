"""Screen 1: Dashboard."""

from __future__ import annotations

import html

import altair as alt
import pandas as pd
import streamlit as st

from core.audit import load_audit_entries
from core.models import APP_NAME, APP_TAGLINE, COMPETITION_LABEL, format_duration
from ui.components import hero_banner, info_card, kpi_card, nav_button, status_pill
from ui.context import (
    compute_summary_counts,
    get_active_paths_and_policy,
    get_store,
    get_workspace_path,
    inspect_active_workspace,
    inspect_research_workspace,
    is_research_workflow,
)


def _render_research_dashboard(store, ws, wf, history, last_run) -> None:
    inv, err = inspect_research_workspace()
    if err:
        st.error(f"Could not scan research folder '{ws}': {err}")
        nav_button("File Discovery", "Open File Discovery to Connect a Workspace", "rdash_fix_ws", "primary")
        return

    counts = inv["counts"]
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        kpi_card("Research Files", counts["total"], f"{counts['categories']} category/ies", "#4F46E5")
    with c2:
        kpi_card("PDF Papers", counts["pdf_count"], "Embedded metadata checked", "#2563EB")
    with c3:
        kpi_card("Supporting Docs", counts["supporting_count"], ".txt, .md, .bib, data", "#059669")
    with c4:
        kpi_card("Duplicate Flags", counts["duplicates"], f"{counts['duplicate_groups']} group(s)", "#DC2626")
    with c5:
        kpi_card("Missing Metadata", counts["missing_metadata"], "Labeled 'Not available'", "#D97706")

    st.write("")
    st.markdown("#### Quick Actions")
    qa1, qa2, qa3, qa4, qa5 = st.columns(5)
    with qa1:
        if st.button("🛠️ Create Workflow", key="rdash_qa_create", width="stretch"):
            st.session_state["builder_edit_id"] = None
            st.session_state["nav_target"] = "Workflow Builder"
            st.rerun()
    with qa2:
        nav_button("File Discovery", "🔍 Discover Files", "rdash_qa_disc")
    with qa3:
        nav_button("Permissions", "🛡️ Permissions", "rdash_qa_perm")
    with qa4:
        nav_button("Execution", "🚀 Execute Workflow", "rdash_qa_exec", "primary")
    with qa5:
        nav_button("Import & Export", "📦 Import & Export", "rdash_qa_pkg")

    st.write("")
    left, right = st.columns([1.32, 1])
    with left:
        st.markdown("#### Research Files by Subject / Category")
        cat_rows = [{"Category": k, "Count": v} for k, v in sorted(inv["category_counts"].items())]
        if cat_rows:
            cat_df = pd.DataFrame(cat_rows)
            chart = (
                alt.Chart(cat_df)
                .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=38)
                .encode(
                    x=alt.X("Category:N", title=None, axis=alt.Axis(labelAngle=-18)),
                    y=alt.Y("Count:Q", title="Files", axis=alt.Axis(tickMinStep=1)),
                    color=alt.value("#4F46E5"),
                    tooltip=["Category", "Count"],
                )
                .properties(height=255, background="#FFFFFF")
                .configure_view(strokeWidth=0, fill="#FFFFFF")
                .configure_axis(gridColor="#E2E8F0", labelColor="#334155", titleColor="#334155")
            )
            st.altair_chart(chart, width="stretch")
        else:
            st.info("No research files found in the active workspace.")
    with right:
        st.markdown("#### Active Ring")
        last_status = last_run.get("status", "NO RUNS YET") if last_run else "NO RUNS YET"
        last_time = last_run.get("timestamp", "Never executed") if last_run else "Never executed"
        info_card(
            str(wf.get("name", "Research Paper Organizer")),
            f"<b>Version:</b> v{html.escape(str(wf.get('version', '1.0.0')))} &nbsp;·&nbsp; "
            f"<b>Type:</b> Research Paper Organizer<br/>"
            f"<b>Workspace:</b> <code>{html.escape(str(ws))}</code><br/>"
            f"<b>Output Format:</b> {html.escape(str(wf.get('export_format', 'both')).upper())}<br/>"
            f"<b>Last Execution Status:</b> {status_pill(last_status)}<br/>"
            f"<b>Last Execution Time:</b> {html.escape(str(last_time))}<br/>"
            f"<b>Originals Protection:</b> Read-only (delete disabled)",
            badge_text="ACTIVE",
        )
        st.markdown("#### Recent Audit Activity")
        recent = load_audit_entries()[:5]
        if recent:
            for rec in recent:
                st.markdown(
                    f"""
                    <div class="rf-step-row" style="padding:0.52rem 0.78rem;">
                        <div style="min-width:0;">
                            <div class="rf-step-title" style="font-size:0.82rem;">{html.escape(str(rec.get('action', '')))}</div>
                            <div class="rf-step-detail" style="font-size:0.74rem;">{html.escape(str(rec.get('timestamp', '')))} · {html.escape(str(rec.get('explanation', ''))[:78])}</div>
                        </div>
                        <div style="margin-left:8px;flex-shrink:0;">{status_pill(rec.get('status', 'INFO'))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            nav_button("Audit", "Open Full Audit Log →", "rdash_open_audit")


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
        title=APP_NAME,
        tagline=APP_TAGLINE,
        subtitle=(
            "Build portable, adaptive, permission-controlled agentic workflows once, "
            "share them as verified .ring.zip packages, approve every sensitive action, and inspect a complete audit trail."
        ),
        show_lifecycle=True,
    )

    if is_research_workflow(wf):
        _render_research_dashboard(store, ws, wf, history, last_run)
        return

    if err:
        st.error(f"Could not inspect workspace '{ws}': {err}")
        nav_button("File Discovery", "Open File Discovery to Connect a Workspace", "dash_fix_ws", "primary")
        return

    # 1. Dashboard Metrics (live from connected workspace)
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

    # 2. Quick Actions (all 5 navigate cleanly to real screens)
    st.markdown("#### Quick Actions")
    qa1, qa2, qa3, qa4, qa5 = st.columns(5)
    with qa1:
        if st.button("🛠️ Create Workflow", key="dash_qa_create", width="stretch"):
            st.session_state["builder_edit_id"] = None
            st.session_state["nav_target"] = "Workflow Builder"
            st.rerun()
    with qa2:
        nav_button("File Discovery", "🔍 Discover Files", "dash_qa_disc")
    with qa3:
        label = (
            f"🗓️ Review Deadlines ({counts['pending_review']})"
            if counts["pending_review"]
            else "🗓️ Review Deadlines"
        )
        nav_button("Deadline Review", label, "dash_qa_dead", "primary" if counts["pending_review"] else "secondary")
    with qa4:
        nav_button("Execution", "🚀 Execute Workflow", "dash_qa_exec", "secondary" if counts["pending_review"] else "primary")
    with qa5:
        nav_button("Import & Export", "📦 Import & Export", "dash_qa_pkg")

    st.write("")

    left, right = st.columns([1.32, 1])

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
            .properties(height=245, background="#FFFFFF")
            .configure_view(strokeWidth=0, fill="#FFFFFF")
            .configure_axis(gridColor="#E2E8F0", labelColor="#334155", titleColor="#334155")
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
                f"({html.escape(str(last_run.get('timestamp', '')))}). Estimated manual effort for reading files, "
                f"verifying deadlines, and building a styled PDF is <b>{format_duration(manual_s)}</b> "
                f"— saving approximately <b>{format_duration(saved_s)}</b> ({speedup:.0f}× faster).<br/>"
                f"<span style='font-size:0.75rem;color:#64748B;'>Automated runtime is measured with <code>perf_counter()</code>; manual time is a transparent heuristic estimate.</span>",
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
        # 3. Active Ring Card
        st.markdown("#### Active Ring")
        report_exists = ctx["paths"]["report_path"].exists()
        layout_label = "Adapted layout detected" if discovery["adapted_layout"] else "Standard layout"
        install_status = "Installed" if wf.get("installed", True) else "Not Installed"
        last_status = last_run.get("status", "NO RUNS YET") if last_run else "NO RUNS YET"
        last_time = last_run.get("timestamp", "Never executed") if last_run else "Never executed"

        info_card(
            str(wf.get("name", "Ring")),
            f"<b>Version:</b> v{html.escape(str(wf.get('version', '1.0.0')))} &nbsp;·&nbsp; "
            f"<b>Installation:</b> {html.escape(install_status)} ({html.escape(str(wf.get('source', 'built-in')).title())})<br/>"
            f"<b>Workspace:</b> <code>{html.escape(str(ws))}</code> ({html.escape(layout_label)})<br/>"
            f"<b>Last Execution Status:</b> {status_pill(last_status)}<br/>"
            f"<b>Last Execution Time:</b> {html.escape(str(last_time))}<br/>"
            f"<b>Total Runs Recorded:</b> {int(wf.get('run_count', 0))}",
            badge_text="ACTIVE" if wf.get("installed", True) else "PENDING",
        )

        # 4. Execution Status & Pending Approvals
        st.markdown("#### Execution Status & Pending Approvals")
        pending_items = []
        if counts["pending_review"]:
            pending_items.append(
                f"• <b>{counts['pending_review']} deadline review(s)</b> awaiting confirmation."
            )
        if report_exists:
            pending_items.append(
                f"• <b>Overwrite approval required</b> to replace <code>{html.escape(ctx['paths']['report_rel_path'])}</code> (backup created automatically)."
            )
        if pending_items:
            exec_body = "<br/>".join(pending_items)
            exec_badge = "APPROVAL REQUIRED"
        else:
            exec_body = (
                f"All deadlines are reviewed and <code>{html.escape(ctx['paths']['report_rel_path'])}</code> "
                "is ready to generate without overwrite prompts."
            )
            exec_badge = "READY"
        info_card("Next Run Readiness", exec_body, badge_text=exec_badge)

        # 5. Recent Activity (real persistent audit log entries)
        st.markdown("#### Recent Audit Activity")
        recent = load_audit_entries()[:5]
        if recent:
            for rec in recent:
                act_safe = html.escape(str(rec.get("action", "")))
                ts_safe = html.escape(str(rec.get("timestamp", "")))
                exp_raw = str(rec.get("explanation", ""))
                exp_safe = html.escape(exp_raw[:78] + ("…" if len(exp_raw) > 78 else ""))
                st.markdown(
                    f"""
                    <div class="rf-step-row" style="padding:0.52rem 0.78rem;">
                        <div style="min-width:0;">
                            <div class="rf-step-title" style="font-size:0.82rem;">{act_safe}</div>
                            <div class="rf-step-detail" style="font-size:0.74rem;">{ts_safe} · {exp_safe}</div>
                        </div>
                        <div style="margin-left:8px;flex-shrink:0;">{status_pill(rec.get('status', 'INFO'))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            nav_button("Audit", "Open Full Audit Log →", "dash_open_audit")
        else:
            st.info("No audit activity recorded yet.")
