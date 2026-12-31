"""Screen 6: Permissions & Security Boundaries."""

from __future__ import annotations

import streamlit as st

from core.audit import log_action
from core.permissions import build_permission_preview, check_permission
from ui.components import info_card, page_header, status_pill
from ui.context import get_active_paths_and_policy, get_store, get_workspace_path, inspect_active_workspace


def render() -> None:
    store = get_store()
    ws = get_workspace_path()
    discovery, assignments, err = inspect_active_workspace()
    ctx = get_active_paths_and_policy(discovery)
    policy = ctx["policy"]
    wf = ctx["workflow"]
    paths = ctx["paths"]
    report_exists = paths["report_path"].exists()

    page_header(
        "Permissions & Security Boundaries",
        "Inspect what this Ring is allowed to access before execution and test blocked unsafe operations.",
        badge="ENFORCED",
    )

    if err:
        st.error(err)
        return

    preview = build_permission_preview(
        policy=policy,
        report_rel_path=paths["report_rel_path"],
        report_exists=report_exists,
        overwrite_approved=bool(st.session_state.get("overwrite_approved_global", False)),
    )

    st.markdown("#### Permission Preview")
    for item in preview:
        st.markdown(
            f"""
            <div class="rf-step-row">
                <div>
                    <div class="rf-step-title">{item['operation']}</div>
                    <div class="rf-step-detail"><b>Scope:</b> <code>{item['scope']}</code> — {item['explanation']}</div>
                </div>
                <div style="margin-left:12px;flex-shrink:0;">{status_pill(item['decision'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    st.markdown("#### Security Policy Details")
    c1, c2 = st.columns(2)
    with c1:
        info_card(
            "Approved Read Locations",
            "<br/>".join(f"• <code>{f}/</code>" for f in policy.get("read_folders", []))
            or "None",
            badge_text="ALLOWED" if policy.get("allow_read") else "BLOCKED",
        )
    with c2:
        info_card(
            "Approved Write Location",
            "<br/>".join(f"• <code>{f}/</code>" for f in policy.get("write_folders", []))
            + f"<br/><span style='font-size:0.78rem;'>Target: <code>{paths['report_rel_path']}</code></span>",
            badge_text="ALLOWED" if policy.get("allow_write") else "BLOCKED",
        )

    st.divider()
    st.markdown("#### Interactive Security Boundary Tester")
    st.caption(
        "Demonstrate how RingForge actively blocks unsafe operations (like deleting files or escaping the workspace) "
        "and records every blocked attempt in the persistent audit log."
    )

    preset_action = st.selectbox(
        "Choose a security test scenario",
        [
            "Try deleting an assignment file (should be BLOCKED)",
            "Try path traversal outside workspace (../secret.txt — should be BLOCKED)",
            "Try writing into coursework folder (should be BLOCKED)",
            "Try overwriting report without approval (should be BLOCKED)",
            "Custom action & path check",
        ],
    )

    if preset_action.startswith("Try deleting"):
        test_action, test_target, test_approved = "delete", f"{policy['read_folders'][0]}/sample.txt", False
    elif preset_action.startswith("Try path traversal"):
        test_action, test_target, test_approved = "read", "../outside_workspace_secret.txt", False
    elif preset_action.startswith("Try writing into"):
        test_action, test_target, test_approved = "write", f"{policy['read_folders'][0]}/injected.pdf", False
    elif preset_action.startswith("Try overwriting"):
        test_action, test_target, test_approved = "overwrite", paths["report_rel_path"], False
    else:
        tc1, tc2, tc3 = st.columns([1, 2, 1])
        test_action = tc1.selectbox("Action", ["read", "write", "overwrite", "restore", "delete"])
        test_target = tc2.text_input("Relative or external target path", value="../secret.txt")
        test_approved = tc3.checkbox("Approved?", value=False)

    if st.button("🛡️ Run Permission Check & Log Result", type="primary"):
        allowed, message = check_permission(
            action=test_action,
            target_path=test_target,
            workspace_path=ws,
            approved=test_approved,
            policy=policy,
        )
        log_action(
            action=f"Security Test ({test_action})",
            target=test_target,
            status="ALLOWED" if allowed else "BLOCKED",
            message=message,
            permission_decision="ALLOWED" if allowed else "DENIED",
            workflow_name=wf.get("name"),
        )
        if allowed:
            st.success(f"✅ {message}")
        else:
            st.error(f"🛑 {message}")
        st.caption("Recorded in the persistent Audit Log.")
