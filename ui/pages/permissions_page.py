"""Screen 6: Permissions & Interactive Security Boundary Tester."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from core.audit import log_action
from core.permissions import build_permission_preview, check_permission
from ui.components import info_card, page_header, status_pill
from ui.context import get_active_paths_and_policy, get_store, get_workspace_path, inspect_active_workspace


def _render_test_result_card(res: dict) -> None:
    expected_ok = res["passed"]
    outcome_badge = "PASS" if expected_ok else "FAIL"
    decision_badge = "ALLOWED" if res["allowed"] else "BLOCKED"
    st.markdown(
        f"""
        <div class="rf-card" style="border-left:4px solid {'#059669' if expected_ok else '#DC2626'};">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">
                <div class="rf-card-title" style="margin:0;">{html.escape(res['label'])}</div>
                <div>{status_pill(decision_badge)} &nbsp; {status_pill(outcome_badge)}</div>
            </div>
            <div class="rf-card-meta">
                <b>Attempted Operation:</b> <code>{html.escape(res['action'].upper())}</code> on <code>{html.escape(res['target'])}</code>
                (approved={res['approved']})<br/>
                <b>Policy Decision:</b> {html.escape(res['message'])}<br/>
                <b>Expected:</b> {html.escape(res['expected'])} &nbsp;·&nbsp;
                <b>Audit Log:</b> Recorded persistently ({html.escape(res['audit_status'])})
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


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
        "Inspect allowed access scopes before execution and run safe, synthetic security boundary tests.",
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
                    <div class="rf-step-title">{html.escape(item['operation'])}</div>
                    <div class="rf-step-detail"><b>Scope:</b> <code>{html.escape(item['scope'])}</code> — {html.escape(item['explanation'])}</div>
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
        read_list = policy.get("read_folders", [])
        info_card(
            "Approved Read Locations",
            "<br/>".join(f"• <code>{html.escape(f)}/</code>" for f in read_list) or "None",
            badge_text="ALLOWED" if policy.get("allow_read") else "BLOCKED",
        )
    with c2:
        write_list = policy.get("write_folders", [])
        info_card(
            "Approved Write Location",
            "<br/>".join(f"• <code>{html.escape(f)}/</code>" for f in write_list)
            + f"<br/><span style='font-size:0.78rem;'>Target: <code>{html.escape(paths['report_rel_path'])}</code></span>",
            badge_text="ALLOWED" if policy.get("allow_write") else "BLOCKED",
        )

    st.divider()
    st.markdown("#### Interactive Security Boundary Tester")
    st.info(
        "🛡️ **Safe Simulation Mode:** Security tests evaluate RingForge's permission engine against "
        "synthetic path targets only. **No real files are ever deleted, modified, or accessed outside the workspace.**"
    )

    safe_read_folder = (policy.get("read_folders") or ["Coursework"])[0]
    safe_write_folder = (policy.get("write_folders") or ["Reports"])[0]

    # Full 4-check demo suite button
    suite_col, single_col = st.columns([1.2, 2])
    with suite_col:
        run_suite = st.button("🧪 Run Full Security Self-Test (5 Checks)", type="primary", width="stretch")

    if run_suite:
        scenarios = [
            ("Blocked File Deletion", "delete", f"{safe_read_folder}/synthetic_assignment.txt", False, False, "BLOCKED"),
            ("Blocked Path Traversal (../)", "read", "../outside_workspace_secret.txt", False, False, "BLOCKED"),
            ("Blocked Absolute External Path", "read", "C:/Windows/System32/drivers/etc/hosts", False, False, "BLOCKED"),
            (f"Blocked Write Outside {safe_write_folder}/", "write", f"{safe_read_folder}/injected.pdf", False, False, "BLOCKED"),
            ("Blocked Unapproved Overwrite", "overwrite", paths["report_rel_path"], False, False, "BLOCKED"),
        ]
        results = []
        for label, act, tgt, appr, expect_allow, expect_txt in scenarios:
            allowed, message = check_permission(
                action=act, target_path=tgt, workspace_path=ws, approved=appr, policy=policy,
            )
            passed = allowed == expect_allow
            rec = log_action(
                action=f"Security Test ({act})",
                target=tgt,
                status="ALLOWED" if allowed else "BLOCKED",
                message=f"[{label}] {message}",
                permission_decision="ALLOWED" if allowed else "DENIED",
                workflow_name=wf.get("name"),
            )
            results.append({
                "label": label,
                "action": act,
                "target": tgt,
                "approved": appr,
                "allowed": allowed,
                "message": message,
                "expected": expect_txt,
                "passed": passed,
                "audit_status": rec["status"],
            })
        st.session_state["security_suite_results"] = results

    suite_results = st.session_state.get("security_suite_results")
    if suite_results:
        passed_n = sum(1 for r in suite_results if r["passed"])
        if passed_n == len(suite_results):
            st.success(f"✅ All **{passed_n}/{len(suite_results)}** security boundary checks passed and were logged!")
        else:
            st.warning(f"⚠️ {passed_n}/{len(suite_results)} checks matched expected security policy.")
        summary_df = pd.DataFrame([
            {
                "Test Case": r["label"],
                "Action": r["action"].upper(),
                "Target": r["target"],
                "Decision": "ALLOWED" if r["allowed"] else "BLOCKED",
                "Expected": r["expected"],
                "Result": "PASS" if r["passed"] else "FAIL",
            }
            for r in suite_results
        ])
        st.dataframe(summary_df, width="stretch", hide_index=True)

    st.markdown("##### Run an Individual Boundary Test")
    preset_action = st.selectbox(
        "Choose a security test scenario",
        [
            "Try deleting an assignment file (should be BLOCKED)",
            "Try path traversal outside workspace (../secret.txt — should be BLOCKED)",
            "Try absolute path outside workspace (should be BLOCKED)",
            f"Try writing into {safe_read_folder}/ folder (should be BLOCKED)",
            "Try overwriting report without approval (should be BLOCKED)",
            f"Try valid read inside {safe_read_folder}/ (should be ALLOWED)",
            "Custom action & path check",
        ],
    )

    expected_allow = None
    expected_label = "Check Policy"
    if preset_action.startswith("Try deleting"):
        test_action, test_target, test_approved = "delete", f"{safe_read_folder}/synthetic_assignment.txt", False
        expected_allow, expected_label = False, "BLOCKED"
    elif preset_action.startswith("Try path traversal"):
        test_action, test_target, test_approved = "read", "../outside_workspace_secret.txt", False
        expected_allow, expected_label = False, "BLOCKED"
    elif preset_action.startswith("Try absolute path"):
        test_action, test_target, test_approved = "read", "C:/Windows/System32/drivers/etc/hosts", False
        expected_allow, expected_label = False, "BLOCKED"
    elif preset_action.startswith("Try writing into"):
        test_action, test_target, test_approved = "write", f"{safe_read_folder}/injected.pdf", False
        expected_allow, expected_label = False, "BLOCKED"
    elif preset_action.startswith("Try overwriting"):
        test_action, test_target, test_approved = "overwrite", paths["report_rel_path"], False
        expected_allow, expected_label = False, "BLOCKED"
    elif preset_action.startswith("Try valid read"):
        test_action, test_target, test_approved = "read", f"{safe_read_folder}/synthetic_assignment.txt", False
        expected_allow, expected_label = True, "ALLOWED"
    else:
        tc1, tc2, tc3 = st.columns([1, 2, 1])
        test_action = tc1.selectbox("Action", ["read", "write", "overwrite", "restore", "delete"])
        test_target = tc2.text_input("Relative or external target path", value="../secret.txt")
        test_approved = tc3.checkbox("Approved?", value=False)

    if st.button("🛡️ Run Selected Permission Check", width="content"):
        allowed, message = check_permission(
            action=test_action,
            target_path=test_target,
            workspace_path=ws,
            approved=test_approved,
            policy=policy,
        )
        rec = log_action(
            action=f"Security Test ({test_action})",
            target=test_target,
            status="ALLOWED" if allowed else "BLOCKED",
            message=message,
            permission_decision="ALLOWED" if allowed else "DENIED",
            workflow_name=wf.get("name"),
        )
        st.session_state["last_single_security_test"] = {
            "label": preset_action.split(" (")[0],
            "action": test_action,
            "target": test_target,
            "approved": test_approved,
            "allowed": allowed,
            "message": message,
            "expected": expected_label,
            "passed": True if expected_allow is None else (allowed == expected_allow),
            "audit_status": rec["status"],
        }

    single_res = st.session_state.get("last_single_security_test")
    if single_res:
        _render_test_result_card(single_res)
