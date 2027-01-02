"""Screen 2: My Workflows."""

from __future__ import annotations

import html

import streamlit as st

from core.audit import log_action
from core.models import BUILTIN_WORKFLOW_IDS, WORKFLOW_TYPES
from core.platform_adapter import get_integration_readiness
from ui.components import info_card, page_header, status_pill
from ui.context import get_store


def render() -> None:
    store = get_store()
    workflows = store.list_workflows()
    active_id = store.get_active_workflow().get("ring_id")

    page_header(
        "My Workflows",
        "Manage installed and created Rings. Switch the active workflow, configure settings, execute, or export.",
        badge=f"{len(workflows)} installed",
    )

    for wf in workflows:
        ring_id = wf["ring_id"]
        is_active = ring_id == active_id
        perms = wf.get("permissions", {})
        wf_type_key = wf.get("workflow_type", "academic_report")
        wf_type_label = WORKFLOW_TYPES.get(wf_type_key, wf_type_key)
        perm_badges = " ".join([
            status_pill(wf_type_label),
            status_pill("READ") if perms.get("read") else status_pill("BLOCKED"),
            status_pill("WRITE") if perms.get("write") else "",
            status_pill("APPROVAL REQUIRED" if perms.get("overwrite") else "NO OVERWRITE"),
            status_pill("NO DELETE" if not perms.get("delete") else "DELETE"),
        ])

        with st.container():
            info_card(
                f"{wf.get('name')}  (v{wf.get('version')})",
                f"<div style='margin-bottom:6px;'>{html.escape(str(wf.get('description', '')))}</div>"
                f"<b>Purpose:</b> {html.escape(str(wf.get('purpose', '')))} &nbsp;·&nbsp; "
                f"<b>Source:</b> {html.escape(str(wf.get('source', 'built-in')).title())} &nbsp;·&nbsp; "
                f"<b>Author:</b> {html.escape(str(wf.get('author', 'RingForge')))}<br/>"
                f"<b>Input folders:</b> {html.escape(', '.join(wf.get('input_folders', [])) or 'Auto-discover')} "
                f"&nbsp;·&nbsp; <b>Output:</b> <code>{html.escape(str(wf.get('output_folder')))}/{html.escape(str(wf.get('report_filename')))}</code><br/>"
                f"<b>Runs:</b> {int(wf.get('run_count', 0))} &nbsp;·&nbsp; "
                f"<b>Last run:</b> {html.escape(str(wf.get('last_run') or 'Never'))}<br/>"
                f"<div style='margin-top:8px;'>{perm_badges}</div>",
                badge_text="ACTIVE" if is_active else "INSTALLED",
            )

            b1, b2, b3, b4, b5 = st.columns([1.2, 1.1, 1.1, 1.1, 0.9])
            with b1:
                if is_active:
                    st.button("✅ Currently Active", key=f"wf_act_{ring_id}", disabled=True, width="stretch")
                elif st.button("Set Active", key=f"wf_sel_{ring_id}", type="primary", width="stretch"):
                    store.set_active_workflow(ring_id)
                    log_action("Workflow Activated", wf.get("name", ring_id), "SUCCESS", f"Activated Ring v{wf.get('version')}.", permission_decision="N/A", workflow_name=wf.get("name"))
                    st.rerun()
            with b2:
                if st.button("🚀 Execute", key=f"wf_exec_{ring_id}", width="stretch"):
                    store.set_active_workflow(ring_id)
                    st.session_state["nav_target"] = "Execution"
                    st.rerun()
            with b3:
                if st.button("🛠️ Configure", key=f"wf_cfg_{ring_id}", width="stretch"):
                    store.set_active_workflow(ring_id)
                    st.session_state["builder_edit_id"] = ring_id
                    st.session_state["nav_target"] = "Workflow Builder"
                    st.rerun()
            with b4:
                if st.button("📦 Export", key=f"wf_exp_{ring_id}", width="stretch"):
                    store.set_active_workflow(ring_id)
                    st.session_state["nav_target"] = "Import & Export"
                    st.rerun()
            with b5:
                if ring_id in BUILTIN_WORKFLOW_IDS:
                    st.button("Core", key=f"wf_core_{ring_id}", disabled=True, width="stretch")
                elif st.button("Remove", key=f"wf_del_{ring_id}", width="stretch"):
                    store.delete_workflow(ring_id)
                    log_action("Workflow Removed", wf.get("name", ring_id), "SUCCESS", "Removed custom workflow from registry.", permission_decision="APPROVED")
                    st.rerun()

        st.write("")

    st.divider()
    st.markdown("### Platform Integration Status")
    readiness = get_integration_readiness()
    col1, col2 = st.columns(2)
    with col1:
        local = readiness["local"]
        info_card(
            local["label"],
            f"{local['description']}<br/><br/>"
            + "<br/>".join(f"• {item}" for item in readiness["implemented_capabilities"][:4]),
            badge_text=local["status"],
        )
    with col2:
        native = readiness["native"]
        info_card(
            native["label"],
            f"{native['description']}<br/><br/><b>Needed to connect natively:</b><br/>"
            + "<br/>".join(f"• {item}" for item in native["requirements_to_connect"]),
            badge_text=native["status"],
        )
