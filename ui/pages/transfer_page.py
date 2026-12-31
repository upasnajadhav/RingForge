"""Screen 10: Portable Workflow Import & Export (PACKAGE, SHARE & INSTALL)."""

from __future__ import annotations

import json

import streamlit as st

from core.audit import log_action
from core.packaging import (
    export_workflow_package,
    install_workflow_package,
    validate_workflow_package,
)
from core.platform_adapter import get_integration_readiness
from ui.components import info_card, page_header, status_pill
from ui.context import get_store, get_workspace_path


def render() -> None:
    store = get_store()
    ws = get_workspace_path()
    workflows = store.list_workflows()

    page_header(
        "Import & Export Rings",
        "PACKAGE and SHARE workflows as portable, checksummed .ring.zip archives — then INSTALL them into any workspace.",
        badge="PORTABLE ZIP v1.0",
    )

    tab_export, tab_import, tab_platform = st.tabs([
        "📤 Export & Share Workflow",
        "📥 Import & Install Package",
        "🔌 Rings Platform Status",
    ])

    # ---------------- EXPORT ----------------
    with tab_export:
        wf_map = {wf["ring_id"]: f"{wf['name']} (v{wf['version']})" for wf in workflows}
        active_id = store.get_active_workflow().get("ring_id")
        ids = list(wf_map.keys())
        default_idx = ids.index(active_id) if active_id in ids else 0

        chosen_id = st.selectbox("Select workflow to package", ids, index=default_idx, format_func=lambda x: wf_map[x])
        wf = store.get_workflow(chosen_id)

        if st.button("📦 Build Portable Ring Package", type="primary"):
            zip_bytes, manifest, filename = export_workflow_package(wf)
            st.session_state["exported_pkg"] = {
                "bytes": zip_bytes,
                "manifest": manifest,
                "filename": filename,
                "ring_name": wf["name"],
            }
            log_action(
                "Workflow Exported",
                filename,
                "SUCCESS",
                f"Packaged '{wf['name']}' v{wf['version']} ({len(zip_bytes):,} bytes, 0 personal files included).",
                permission_decision="ALLOWED",
                workflow_name=wf["name"],
            )
            st.success(f"Built portable package `{filename}` ({len(zip_bytes):,} bytes) with SHA-256 checksums!")

        exported = st.session_state.get("exported_pkg")
        if exported:
            manifest = exported["manifest"]
            info_card(
                exported["filename"],
                f"<b>Workflow:</b> {manifest['name']} (v{manifest['version']})<br/>"
                f"<b>Personal files bundled:</b> <b>No (0 files)</b><br/>"
                f"<b>Archive contents:</b> {', '.join(manifest['files'])}<br/>"
                f"<b>Requested permissions:</b> "
                + ", ".join(k for k, v in manifest["permissions"].items() if v),
                badge_text="READY TO SHARE",
            )
            d1, d2 = st.columns(2)
            with d1:
                st.download_button(
                    f"⬇️ Download {exported['filename']}",
                    data=exported["bytes"],
                    file_name=exported["filename"],
                    mime="application/zip",
                    type="primary",
                    width="stretch",
                )
            with d2:
                st.download_button(
                    "📄 Download manifest.json",
                    data=json.dumps(manifest, indent=2).encode("utf-8"),
                    file_name="manifest.json",
                    mime="application/json",
                    width="stretch",
                )
            with st.expander("Inspect Package Manifest (JSON)", expanded=False):
                st.json(manifest)

    # ---------------- IMPORT ----------------
    with tab_import:
        st.markdown("Upload a `.ring.zip` or `.zip` workflow package exported from RingForge.")
        uploaded = st.file_uploader("Upload Ring Package (.zip)", type=["zip"])

        pkg_bytes = None
        pkg_label = ""
        if uploaded is not None:
            pkg_bytes = uploaded.getvalue()
            pkg_label = uploaded.name
        elif st.session_state.get("exported_pkg"):
            if st.button("Use Last Exported Package for Demo Install"):
                st.session_state["demo_import_bytes"] = st.session_state["exported_pkg"]["bytes"]
                st.session_state["demo_import_name"] = st.session_state["exported_pkg"]["filename"]
            if st.session_state.get("demo_import_bytes"):
                pkg_bytes = st.session_state["demo_import_bytes"]
                pkg_label = st.session_state["demo_import_name"]

        if pkg_bytes is not None:
            validation = validate_workflow_package(pkg_bytes)

            if not validation["valid"]:
                st.error("❌ **Package validation failed — installation blocked.**")
                for err_msg in validation["errors"]:
                    st.error(f"• {err_msg}")
                log_action(
                    "Package Validation",
                    pkg_label or "uploaded.zip",
                    "BLOCKED",
                    "; ".join(validation["errors"]),
                    permission_decision="DENIED",
                )
            else:
                st.success(f"✅ Package `{pkg_label}` passed structure and SHA-256 integrity validation!")
                for warn_msg in validation["warnings"]:
                    st.warning(warn_msg)

                manifest = validation["manifest"]
                config = validation["config"]

                info_card(
                    f"{manifest['name']} (v{manifest['version']})",
                    f"{manifest.get('description', '')}<br/><br/>"
                    f"<b>Ring ID:</b> <code>{manifest['ring_id']}</code> &nbsp;·&nbsp; "
                    f"<b>Author:</b> {manifest.get('author', 'Unknown')} &nbsp;·&nbsp; "
                    f"<b>Format:</b> v{manifest.get('format_version')}<br/>"
                    f"<b>Dependencies:</b> {', '.join(manifest.get('dependencies', []))}<br/>"
                    f"<b>Files inside package:</b> {', '.join(validation['members'])}",
                    badge_text="VALID",
                )

                st.markdown("#### Review & Approve Requested Permissions")
                req = manifest.get("permissions", {})
                p1, p2, p3, p4, p5 = st.columns(5)
                app_read = p1.checkbox("Read Files", value=bool(req.get("read")), disabled=not req.get("read"), key="imp_read")
                app_write = p2.checkbox("Write Reports", value=bool(req.get("write")), disabled=not req.get("write"), key="imp_write")
                app_overwrite = p3.checkbox("Overwrite (ask first)", value=bool(req.get("overwrite")), disabled=not req.get("overwrite"), key="imp_ow")
                app_restore = p4.checkbox("Restore Backups", value=bool(req.get("restore")), disabled=not req.get("restore"), key="imp_res")
                app_delete = p5.checkbox("Delete Files", value=False, disabled=not req.get("delete"), key="imp_del")

                if req.get("delete"):
                    st.error("⚠️ This package requests DELETE permission. Leave unchecked unless you fully trust the author.")

                st.markdown("#### Adapt to Target Workspace")
                ac1, ac2 = st.columns(2)
                with ac1:
                    target_out = st.text_input(
                        "Output Folder in Current Workspace",
                        value=config.get("output_folder", "Reports"),
                        help="Change this if your target workspace uses a renamed folder like 'Weekly Reports'.",
                    )
                with ac2:
                    target_inputs = st.text_input(
                        "Input Folder Hints (comma-separated)",
                        value=", ".join(config.get("input_folders", ["Coursework", "Notes"])),
                    )

                if st.button("✅ Approve & Install Workflow", type="primary", width="stretch"):
                    approved_perms = {
                        "read": app_read,
                        "write": app_write,
                        "overwrite": app_overwrite,
                        "restore": app_restore,
                        "delete": app_delete,
                    }
                    res = install_workflow_package(
                        zip_source=pkg_bytes,
                        state_store=store,
                        approved_permissions=approved_perms,
                        custom_output_folder=target_out.strip() or "Reports",
                        adapted_input_folders=[f.strip() for f in target_inputs.split(",") if f.strip()],
                        set_active=True,
                    )
                    if res["success"]:
                        inst = res["workflow"]
                        st.session_state.pop("demo_import_bytes", None)
                        log_action(
                            "Workflow Installed",
                            f"{inst['name']} (v{inst['version']})",
                            "SUCCESS",
                            f"Installed into workspace '{ws}' (output: {inst['output_folder']}).",
                            permission_decision="APPROVED",
                            workflow_name=inst["name"],
                        )
                        st.success(
                            f"Installed **{inst['name']}** (v{inst['version']}) and set it as active! "
                            "You can now run it from the Execution screen."
                        )
                    else:
                        st.error("Installation failed: " + "; ".join(res["errors"]))

    # ---------------- PLATFORM STATUS ----------------
    with tab_platform:
        readiness = get_integration_readiness()
        st.markdown("#### Honest Platform Integration Breakdown")
        c1, c2 = st.columns(2)
        with c1:
            local = readiness["local"]
            info_card(
                local["label"],
                local["description"],
                badge_text=local["status"],
            )
            st.markdown("**Implemented Capabilities:**")
            for item in readiness["implemented_capabilities"]:
                st.markdown(f"- ✅ {item}")
        with c2:
            native = readiness["native"]
            info_card(
                native["label"],
                native["description"],
                badge_text=native["status"],
            )
            st.markdown("**Still Required for Official Native Integration:**")
            for item in readiness["pending_for_native_platform"]:
                st.markdown(f"- ⏳ {item}")
        st.info(
            "RingForge intentionally keeps core workflow logic independent of any specific platform API "
            "and never invents undocumented endpoints or SDK calls."
        )
