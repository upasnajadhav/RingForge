"""Screen 3: Workflow Builder (CREATE & CONFIGURE lifecycle stages)."""

from __future__ import annotations

import json
import re

import streamlit as st

from core.audit import log_action
from core.models import (
    DEFAULT_DEPENDENCIES,
    EXPORT_FORMATS,
    RING_FORMAT_VERSION,
    SUPPORTED_PURPOSES,
    WORKFLOW_TYPES,
    now_iso,
)
from ui.components import page_header
from ui.context import get_store


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "custom-ring"


def render() -> None:
    store = get_store()
    edit_id = st.session_state.get("builder_edit_id")
    editing_wf = store.get_workflow(edit_id) if edit_id else None

    page_header(
        "Workflow Builder",
        "CREATE and CONFIGURE a reusable, permission-controlled Ring with portable folder hints.",
        badge="EDITING" if editing_wf else "CREATE NEW",
    )

    mode = st.radio(
        "Builder Mode",
        ["Edit Existing Workflow", "Create New Workflow"],
        index=0 if editing_wf else 1,
        horizontal=True,
    )

    if mode == "Edit Existing Workflow":
        wfs = store.list_workflows()
        names = {wf["ring_id"]: f"{wf['name']} (v{wf['version']})" for wf in wfs}
        ids = list(names.keys())
        default_idx = ids.index(edit_id) if edit_id in ids else 0
        selected_id = st.selectbox("Select Workflow to Edit", ids, index=default_idx, format_func=lambda x: names[x])
        base = store.get_workflow(selected_id) or {}
    else:
        st.session_state["builder_edit_id"] = None
        base = {
            "ring_id": "",
            "name": "",
            "version": "1.0.0",
            "description": "",
            "purpose": SUPPORTED_PURPOSES[0],
            "author": "Student Developer",
            "input_folders": ["Coursework", "Notes", "Assignments", "Academic"],
            "auto_discover_inputs": True,
            "output_folder": "Reports",
            "report_filename": "weekly_report.pdf",
            "permissions": {
                "read": True,
                "write": True,
                "overwrite": True,
                "restore": True,
                "delete": False,
            },
            "instructions": (
                "1. Connect an academic workspace.\n"
                "2. Discover files and confirm deadlines.\n"
                "3. Approve permissions and execute report generation."
            ),
        }

    with st.form("workflow_builder_form"):
        col1, col2 = st.columns([1.5, 0.8])
        with col1:
            name = st.text_input("Workflow Name *", value=base.get("name", ""), placeholder="e.g., Semester Lab Tracker Ring")
            type_keys = list(WORKFLOW_TYPES.keys())
            cur_type = base.get("workflow_type", "academic_report")
            type_idx = type_keys.index(cur_type) if cur_type in type_keys else 0
            workflow_type = st.selectbox(
                "Workflow Engine Type",
                type_keys,
                index=type_idx,
                format_func=lambda k: WORKFLOW_TYPES[k],
            )
            purpose_idx = SUPPORTED_PURPOSES.index(base.get("purpose")) if base.get("purpose") in SUPPORTED_PURPOSES else 0
            purpose = st.selectbox("Purpose", SUPPORTED_PURPOSES, index=purpose_idx)
        with col2:
            version = st.text_input("Version *", value=base.get("version", "1.0.0"), placeholder="1.0.0")
            author = st.text_input("Author", value=base.get("author", "Student Developer"))
            cur_fmt = base.get("export_format", "pdf")
            fmt_idx = EXPORT_FORMATS.index(cur_fmt) if cur_fmt in EXPORT_FORMATS else 0
            export_format = st.selectbox(
                "Report Output Format",
                EXPORT_FORMATS,
                index=fmt_idx,
                format_func=lambda f: f.upper() if f != "both" else "Both (PDF + CSV)",
            )

        description = st.text_area(
            "Description",
            value=base.get("description", ""),
            height=90,
            placeholder="Describe what this Ring automates and how it adapts to different workspaces...",
        )

        st.markdown("#### Folder Configuration")
        f1, f2, f3 = st.columns(3)
        with f1:
            input_folders_raw = st.text_input(
                "Preferred Input Folders (comma-separated)",
                value=", ".join(base.get("input_folders", ["Coursework", "Notes"])),
            )
        with f2:
            output_folder = st.text_input("Output Folder", value=base.get("output_folder", "Reports"))
        with f3:
            report_filename = st.text_input("Report Filename", value=base.get("report_filename", "weekly_report.pdf"))

        auto_discover = st.checkbox(
            "Enable adaptive auto-discovery when folder names differ (recommended)",
            value=bool(base.get("auto_discover_inputs", True)),
        )
        include_supporting = st.checkbox(
            "Include supporting documents (.txt, .md, .bib, .csv, .json) for Research Organizer workflows",
            value=bool(base.get("include_supporting_docs", True)),
        )

        st.markdown("#### Permitted Operations")
        perms_base = base.get("permissions", {})
        p1, p2, p3, p4, p5 = st.columns(5)
        allow_read = p1.checkbox("Read Files", value=bool(perms_base.get("read", True)))
        allow_write = p2.checkbox("Write Reports", value=bool(perms_base.get("write", True)))
        allow_overwrite = p3.checkbox("Overwrite (ask first)", value=bool(perms_base.get("overwrite", True)))
        allow_restore = p4.checkbox("Restore Backups", value=bool(perms_base.get("restore", True)))
        allow_delete = p5.checkbox("Delete Files (unsafe)", value=bool(perms_base.get("delete", False)))

        if allow_delete:
            st.warning("Enabling Delete allows deletion only when explicitly confirmed at runtime. Recommended: keep disabled.")

        instructions = st.text_area(
            "Workflow Instructions (included in exported package)",
            value=base.get("instructions", ""),
            height=110,
        )

        set_active = st.checkbox("Set this workflow as Active after saving", value=True)
        submitted = st.form_submit_button("💾 Save Workflow Configuration", type="primary", width="stretch")

    input_folders = [f.strip() for f in input_folders_raw.split(",") if f.strip()]
    ring_id = base.get("ring_id") or _slugify(name) if name.strip() else "untitled-ring"
    preview_obj = {
        "ring_id": ring_id,
        "name": name.strip() or "Untitled Ring",
        "version": version.strip() or "1.0.0",
        "description": description.strip(),
        "purpose": purpose,
        "workflow_type": workflow_type,
        "export_format": export_format,
        "include_supporting_docs": include_supporting,
        "author": author.strip() or "RingForge User",
        "source": base.get("source", "custom") if mode == "Edit Existing Workflow" else "custom",
        "installed": True,
        "installed_at": base.get("installed_at") or now_iso(),
        "status": "Active",
        "input_folders": input_folders or ["Coursework", "Notes"],
        "auto_discover_inputs": auto_discover,
        "output_folder": output_folder.strip() or "Reports",
        "report_filename": report_filename.strip() or "weekly_report.pdf",
        "permissions": {
            "read": allow_read,
            "write": allow_write,
            "overwrite": allow_overwrite,
            "restore": allow_restore,
            "delete": allow_delete,
        },
        "adaptive_folder_hints": base.get("adaptive_folder_hints", {}),
        "dependencies": base.get("dependencies", list(DEFAULT_DEPENDENCIES)),
        "instructions": instructions.strip(),
        "format_version": RING_FORMAT_VERSION,
        "last_run": base.get("last_run"),
        "run_count": base.get("run_count", 0),
    }

    if submitted:
        if not name.strip():
            st.error("Please provide a Workflow Name.")
        elif not version.strip():
            st.error("Please provide a Version (e.g., 1.0.0).")
        else:
            store.save_workflow(preview_obj, set_active=set_active)
            st.session_state["builder_edit_id"] = preview_obj["ring_id"]
            log_action(
                "Workflow Saved",
                preview_obj["name"],
                "SUCCESS",
                f"Saved Ring '{preview_obj['ring_id']}' v{preview_obj['version']} (output: {preview_obj['output_folder']}).",
                permission_decision="N/A",
                workflow_name=preview_obj["name"],
            )
            st.success(f"Saved workflow '{preview_obj['name']}' (v{preview_obj['version']}). Ready to Package or Execute!")

    with st.expander("Preview Portable Workflow Configuration (JSON)", expanded=False):
        st.json(preview_obj)
