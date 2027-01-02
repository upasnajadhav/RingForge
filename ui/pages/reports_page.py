"""Screen 8: Reports, Overdue Analysis, and Backup & Restore."""

from __future__ import annotations

from datetime import date, datetime
import html
from pathlib import Path

import pandas as pd
import streamlit as st

from core.audit import log_action
from core.backup import create_backup, list_backups, restore_backup
from core.permissions import check_permission
from core.report_generator import classify_assignment, parse_deadline
from ui.components import info_card, kpi_card, nav_button, page_header
from ui.context import (
    compute_summary_counts,
    get_active_paths_and_policy,
    get_store,
    get_workspace_path,
    inspect_active_workspace,
    inspect_research_workspace,
    is_research_workflow,
)


def _render_research_reports(store, ws, wf) -> None:
    inv, err = inspect_research_workspace()
    out_folder = store.get_preferred_output_folder(ws) or wf.get("output_folder", "Reports")
    stem = Path(wf.get("report_filename") or "research_inventory.pdf").stem
    pdf_path = ws / out_folder / f"{stem}.pdf"
    csv_path = ws / out_folder / f"{stem}.csv"
    backup_folder = ws / out_folder / "Backups"

    page_header(
        "Research Inventory Reports & Backups",
        "Download generated PDF/CSV research inventories, review duplicates, and safely restore prior backups.",
    )
    if err:
        st.error(err)
        return

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### PDF Inventory Report")
        if pdf_path.exists():
            info_card(pdf_path.name, f"<b>Size:</b> {pdf_path.stat().st_size / 1024:.1f} KB · <code>{html.escape(out_folder + '/' + pdf_path.name)}</code>", badge_text="AVAILABLE")
            st.download_button("⬇️ Download PDF Inventory", data=pdf_path.read_bytes(), file_name=pdf_path.name, mime="application/pdf", type="primary", width="stretch")
        else:
            info_card("No PDF inventory yet", f"Run the Research Paper Organizer to create <code>{html.escape(out_folder + '/' + pdf_path.name)}</code>.", badge_text="PENDING")
    with c2:
        st.markdown("#### CSV Inventory Report")
        if csv_path.exists():
            info_card(csv_path.name, f"<b>Size:</b> {csv_path.stat().st_size / 1024:.1f} KB · <code>{html.escape(out_folder + '/' + csv_path.name)}</code>", badge_text="AVAILABLE")
            st.download_button("⬇️ Download CSV Inventory", data=csv_path.read_bytes(), file_name=csv_path.name, mime="text/csv", width="stretch")
        else:
            info_card("No CSV inventory yet", f"Run the Research Paper Organizer to create <code>{html.escape(out_folder + '/' + csv_path.name)}</code>.", badge_text="PENDING")

    st.divider()
    st.markdown("#### Backup History & Safe Restore (PDF & CSV)")
    backups = list_backups(backup_folder, extensions=(".pdf", ".csv"))
    if not backups:
        st.info("No timestamped inventory backups exist yet.")
        return

    st.dataframe(
        pd.DataFrame([{"Backup File": b["name"], "Created At": b["created_at"], "Size (KB)": b["size_kb"]} for b in backups]),
        width="stretch",
        hide_index=True,
    )
    selected_name = st.selectbox("Select a backup to download or restore", [b["name"] for b in backups])
    selected = next(b for b in backups if b["name"] == selected_name)
    selected_path = Path(selected["path"])
    restore_target = csv_path if selected_path.suffix.lower() == ".csv" else pdf_path
    confirm_restore = st.checkbox(
        f"I confirm restoring '{selected_name}' over '{restore_target.name}' (current file backed up first).",
        key="res_confirm_restore",
    )
    b1, b2 = st.columns(2)
    with b1:
        mime = "text/csv" if selected_path.suffix.lower() == ".csv" else "application/pdf"
        st.download_button("⬇️ Download Selected Backup", data=selected_path.read_bytes(), file_name=selected_name, mime=mime, width="stretch")
    with b2:
        if st.button("↩️ Restore Selected Backup", type="primary", width="stretch", key="res_restore_btn"):
            policy = {"read_folders": ["*"], "write_folders": [out_folder], "allow_restore": bool(wf.get("permissions", {}).get("restore", True))}
            allowed, msg = check_permission("restore", f"{out_folder}/{restore_target.name}", ws, approved=confirm_restore, policy=policy)
            if not allowed:
                st.error(f"🛑 {msg}")
                log_action("Restore", str(restore_target), "BLOCKED", msg, permission_decision="DENIED", workflow_name=wf.get("name"))
            else:
                if restore_target.exists():
                    create_backup(restore_target, backup_folder=backup_folder)
                restore_backup(selected_path, restore_target)
                log_action("Restore", str(restore_target), "SUCCESS", f"Restored from {selected_name}.", permission_decision="APPROVED", workflow_name=wf.get("name"))
                st.success(f"Restored `{restore_target.name}` from `{selected_name}`!")
                st.rerun()


def render() -> None:
    store = get_store()
    ws = get_workspace_path()
    active_wf = store.get_active_workflow()
    if is_research_workflow(active_wf):
        _render_research_reports(store, ws, active_wf)
        return

    discovery, assignments, err = inspect_active_workspace()
    ctx = get_active_paths_and_policy(discovery)
    wf = ctx["workflow"]
    paths = ctx["paths"]
    policy = ctx["policy"]

    report_path = paths["report_path"]
    backup_folder = paths["backup_folder"]

    page_header(
        "Reports & Backups",
        "Download the latest academic PDF report, analyze overdue tasks, and safely restore previous backups.",
    )

    if err:
        st.error(err)
        return

    counts = compute_summary_counts(assignments)

    # Latest Report Card
    c1, c2 = st.columns([1.4, 1])
    with c1:
        st.markdown("#### Latest Generated Report")
        if report_path.exists():
            stat = report_path.stat()
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            info_card(
                report_path.name,
                f"<b>Location:</b> <code>{html.escape(paths['report_rel_path'])}</code><br/>"
                f"<b>Size:</b> {stat.st_size / 1024:.1f} KB<br/>"
                f"<b>Last updated:</b> {modified}",
                badge_text="AVAILABLE",
            )
            with report_path.open("rb") as fh:
                st.download_button(
                    "⬇️ Download Latest Report (PDF)",
                    data=fh.read(),
                    file_name=report_path.name,
                    mime="application/pdf",
                    type="primary",
                    width="stretch",
                )
        else:
            info_card(
                "No report generated yet",
                f"Target path: <code>{html.escape(paths['report_rel_path'])}</code>. Run the workflow to create your first PDF report.",
                badge_text="PENDING",
            )
            nav_button("Execution", "🚀 Go to Execution", "rep_to_exec", "primary")

    with c2:
        st.markdown("#### Live Summary Snapshot")
        k1, k2 = st.columns(2)
        with k1:
            kpi_card("Overdue", counts["overdue"], "Incomplete past due", "#DC2626")
            st.write("")
            kpi_card("Completed", counts["completed"], "Never overdue", "#059669")
        with k2:
            kpi_card("Upcoming", counts["upcoming"], "Scheduled ahead", "#2563EB")
            st.write("")
            kpi_card("Unconfirmed", counts["unconfirmed"], "Needs date", "#D97706")

    # Overdue Analysis Table
    st.divider()
    st.markdown("#### Overdue & Deadline Analysis")
    today = date.today()
    rows = []
    for a in assignments:
        cls = classify_assignment(a, today)
        parsed = parse_deadline(a.get("due_date", ""))
        days_delta = (parsed - today).days if parsed else None
        if cls == "COMPLETED":
            timing = "Completed"
        elif days_delta is None:
            timing = "Unconfirmed"
        elif days_delta < 0:
            timing = f"{abs(days_delta)} day(s) overdue"
        elif days_delta == 0:
            timing = "Due today"
        else:
            timing = f"In {days_delta} day(s)"

        rows.append({
            "Assignment": a["name"],
            "Folder": a["folder"],
            "Deadline": a["due_date"],
            "Reported Status": a["status"],
            "Classification": cls,
            "Timing": timing,
            "Source": a["deadline_source"],
        })
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("No assignments found in workspace.")

    # Backup History & Restore
    st.divider()
    st.markdown("#### Backup History & Safe Restore")
    backups = list_backups(backup_folder)

    if not backups:
        st.info("No timestamped backups exist yet. A backup is created automatically whenever an existing report is overwritten.")
        return

    st.dataframe(
        pd.DataFrame([
            {
                "Backup File": b["name"],
                "Created At": b["created_at"],
                "Size (KB)": b["size_kb"],
            }
            for b in backups
        ]),
        width="stretch",
        hide_index=True,
    )

    selected_name = st.selectbox("Select a backup to download or restore", [b["name"] for b in backups])
    selected = next(b for b in backups if b["name"] == selected_name)
    selected_path = Path(selected["path"])

    confirm_restore = st.checkbox(
        f"I confirm restoring '{selected_name}' over '{report_path.name}' (the current report will be backed up first).",
        key="confirm_restore_checkbox",
    )

    b1, b2 = st.columns(2)
    with b1:
        with selected_path.open("rb") as fh:
            st.download_button(
                "⬇️ Download Selected Backup",
                data=fh.read(),
                file_name=selected_name,
                mime="application/pdf",
                width="stretch",
            )
    with b2:
        if st.button("↩️ Restore Selected Backup", type="primary", width="stretch"):
            allowed, message = check_permission(
                action="restore",
                target_path=paths["report_rel_path"],
                workspace_path=ws,
                approved=confirm_restore,
                policy=policy,
            )
            if not allowed:
                st.error(f"🛑 {message}")
                log_action(
                    "Restore", str(report_path), "BLOCKED", message,
                    permission_decision="DENIED", workflow_name=wf.get("name"),
                )
            else:
                try:
                    safety_bk = None
                    if report_path.exists():
                        safety_bk = create_backup(report_path, backup_folder=backup_folder)
                        if safety_bk:
                            log_action(
                                "Backup", str(safety_bk), "SUCCESS",
                                f"Safety backup created before restoring {selected_name}.",
                                permission_decision="ALLOWED", workflow_name=wf.get("name"),
                            )
                    restore_backup(selected_path, report_path)
                    log_action(
                        "Restore", str(report_path), "SUCCESS",
                        f"Restored previous report from {selected_name}.",
                        permission_decision="APPROVED", workflow_name=wf.get("name"),
                    )
                    st.success(f"Restored report from `{selected_name}` successfully!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Restore failed: {exc}")
                    log_action(
                        "Restore", str(report_path), "FAILED", str(exc),
                        permission_decision="APPROVED", workflow_name=wf.get("name"),
                    )
