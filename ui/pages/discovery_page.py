"""Screen 4: Adaptive File Discovery."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from core.audit import log_action
from ui.components import kpi_card, page_header
from ui.context import available_workspaces, get_store, get_workspace_path, inspect_active_workspace


def render() -> None:
    store = get_store()
    ws = get_workspace_path()

    page_header(
        "File Discovery & Adaptation",
        "Recursively inspect any workspace, detect academic files regardless of folder names, and resolve source ambiguities.",
    )

    # Workspace selector
    with st.container(border=True):
        c1, c2, c3 = st.columns([1.4, 1.8, 0.9])
        presets = available_workspaces()
        with c1:
            selected_preset = st.selectbox(
                "Quick Workspace Switch",
                presets,
                index=presets.index(str(ws)) if str(ws) in presets else 0,
            )
        with c2:
            custom_ws = st.text_input(
                "Or enter any workspace folder path",
                value=str(ws),
                placeholder="sample_workspace_alt or C:/path/to/workspace",
            )
        with c3:
            st.write("")
            st.write("")
            if st.button("Connect", type="primary", width="stretch"):
                target = custom_ws.strip() or selected_preset
                if not Path(target).exists():
                    st.error(f"Folder not found: {target}")
                else:
                    store.set_active_workspace(target)
                    log_action("Workspace Connected", target, "SUCCESS", "Connected workspace for adaptive discovery.", permission_decision="ALLOWED")
                    st.rerun()

        if selected_preset != str(ws) and custom_ws.strip() == str(ws):
            if st.button(f"Switch to '{selected_preset}'", width="content"):
                store.set_active_workspace(selected_preset)
                st.rerun()

    discovery, assignments, err = inspect_active_workspace()

    col_btn, col_info = st.columns([1, 2.5])
    with col_btn:
        if st.button("🔍 Re-scan & Log Discovery", type="primary", width="stretch"):
            if err:
                log_action("File Discovery", str(ws), "FAILED", err, permission_decision="DENIED")
                st.error(err)
            else:
                log_action(
                    "File Discovery",
                    str(ws),
                    "SUCCESS",
                    f"Discovered {discovery['total_files']} files, {len(discovery['assignments'])} assignment(s), "
                    f"{len(discovery['trackers'])} tracker(s).",
                    permission_decision="ALLOWED",
                    workflow_name=store.get_active_workflow().get("name"),
                )
                st.success(f"Scan complete: {discovery['total_files']} files classified.")

    if err:
        st.error(f"Discovery failed: {err}")
        return

    with col_info:
        if discovery["adapted_layout"]:
            st.info(
                "✨ **Adapted Folder Layout Detected:** Workspace does not use the default "
                "`Coursework / Notes / Reports` names — RingForge automatically mapped folders by content."
            )
        else:
            st.success("Standard workspace layout detected (`Coursework / Notes / Reports`).")

    # Summary KPIs
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        kpi_card("Total Files", discovery["total_files"], "Recursive scan", "#4F46E5")
    with k2:
        kpi_card("Assignments", len(discovery["assignments"]), "Structured .txt/.md", "#059669")
    with k3:
        kpi_card("Trackers", len(discovery["trackers"]), "Active .csv files", "#2563EB")
    with k4:
        kpi_card("Notes", len(discovery["notes"]), "Supporting notes", "#7C3AED")
    with k5:
        kpi_card("Ambiguities", len(discovery["ambiguities"]), f"{len(discovery['warnings'])} warning(s)", "#D97706")

    st.write("")

    # Warnings & Ambiguity Resolution
    if discovery["warnings"]:
        st.markdown("#### Warnings & Source Notes")
        for warn in discovery["warnings"]:
            if warn["level"] == "warning":
                st.warning(f"**{warn['title']}:** {warn['message']}")
            else:
                st.info(f"**{warn['title']}:** {warn['message']}")

    if discovery["ambiguities"]:
        st.markdown("#### Resolve Ambiguities")
        if len(discovery["trackers"]) > 1:
            tracker_opts = ["Auto (check all)"] + [t["relative_path"] for t in discovery["trackers"]]
            current_pref = store.get_preferred_tracker(ws) or "Auto (check all)"
            chosen = st.selectbox(
                "Select authoritative deadline tracker CSV",
                tracker_opts,
                index=tracker_opts.index(current_pref) if current_pref in tracker_opts else 0,
            )
            if st.button("Save Tracker Choice"):
                val = None if chosen == "Auto (check all)" else chosen
                store.set_preferred_tracker(ws, val)
                log_action("Ambiguity Resolved", str(ws), "SUCCESS", f"Selected tracker: {chosen}.", permission_decision="APPROVED")
                st.success(f"Saved preferred tracker: {chosen}")
                st.rerun()

        if len(discovery["folder_mapping"]["report_folders"]) > 1:
            rf_opts = discovery["folder_mapping"]["report_folders"]
            current_out = store.get_preferred_output_folder(ws) or discovery["folder_mapping"]["suggested_output_folder"]
            chosen_out = st.selectbox(
                "Select preferred report output folder",
                rf_opts,
                index=rf_opts.index(current_out) if current_out in rf_opts else 0,
            )
            if st.button("Save Output Folder Choice"):
                store.set_preferred_output_folder(ws, chosen_out)
                log_action("Output Folder Selected", chosen_out, "SUCCESS", f"User selected '{chosen_out}' as output folder.", permission_decision="APPROVED")
                st.success(f"Saved preferred output folder: {chosen_out}")
                st.rerun()

    # Folder Structure Mapping
    st.markdown("#### Detected Folder Structure & Roles")
    tree_df = pd.DataFrame([
        {
            "Folder": f["folder"],
            "Detected Role": f["detected_role"],
            "Files": f["file_count"],
            "Categories": ", ".join(f"{k} ({v})" for k, v in sorted(f["categories"].items())),
        }
        for f in discovery["folder_tree"]
    ])
    if not tree_df.empty:
        st.dataframe(tree_df, width="stretch", hide_index=True)

    # Full File Table
    st.markdown("#### Discovered Files")
    cats = ["All"] + sorted({r["category"] for r in discovery["files"]})
    selected_cat = st.selectbox("Filter by category", cats, index=0)
    rows = [
        r for r in discovery["files"]
        if selected_cat == "All" or r["category"] == selected_cat
    ]
    if rows:
        files_df = pd.DataFrame([
            {
                "File": r["name"],
                "Relative Path": r["relative_path"],
                "Category": r["category"],
                "Confidence": r["confidence"].title(),
                "Size (B)": r["size_bytes"],
                "Detection Reason": r["reason"],
            }
            for r in rows
        ])
        st.dataframe(files_df, width="stretch", hide_index=True)
    else:
        st.info("No files match this filter.")
