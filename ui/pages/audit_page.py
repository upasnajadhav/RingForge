"""Screen 9: Persistent Audit Log."""

from __future__ import annotations

import html
import json

import pandas as pd
import streamlit as st

from core.audit import filter_audit_entries, load_audit_entries
from ui.components import kpi_card, page_header, status_pill


def render() -> None:
    page_header(
        "Audit Log",
        "Complete, persistent execution history recording timestamps, actions, targets, permission decisions, and outcomes.",
    )

    entries = load_audit_entries(include_legacy=True)

    total = len(entries)
    allowed_count = sum(1 for e in entries if str(e.get("permission_decision", "")).upper() in ("ALLOWED", "APPROVED"))
    denied_count = sum(1 for e in entries if str(e.get("permission_decision", "")).upper() == "DENIED")
    failed_count = sum(1 for e in entries if str(e.get("status", "")).upper() in ("FAILED", "ERROR"))

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_card("Total Events", total, "Persisted on disk", "#4F46E5")
    with k2:
        kpi_card("Allowed / Approved", allowed_count, "Authorized actions", "#059669")
    with k3:
        kpi_card("Blocked / Denied", denied_count, "Safely prevented", "#DC2626")
    with k4:
        kpi_card("Failed", failed_count, "Handled exceptions", "#D97706")

    st.write("")

    if not entries:
        st.info("No audit entries recorded yet.")
        return

    # Filters
    f1, f2, f3, f4 = st.columns([1.8, 1.1, 1.0, 1.0])
    search = f1.text_input("Search audit history", placeholder="Search action, target, explanation...")
    actions = ["All"] + sorted({e.get("action", "") for e in entries if e.get("action")})
    statuses = ["All"] + sorted({e.get("status", "").upper() for e in entries if e.get("status")})
    decisions = ["All"] + sorted({e.get("permission_decision", "").upper() for e in entries if e.get("permission_decision")})

    action_filter = f2.selectbox("Action", actions)
    status_filter = f3.selectbox("Result", statuses)
    decision_filter = f4.selectbox("Permission", decisions)

    filtered = filter_audit_entries(entries, search, action_filter, status_filter, decision_filter)
    st.caption(f"Showing **{len(filtered)}** of **{total}** recorded event(s).")

    df = pd.DataFrame([
        {
            "Timestamp": e.get("timestamp", ""),
            "Action": e.get("action", ""),
            "Target": e.get("target", ""),
            "Permission Decision": e.get("permission_decision", "N/A"),
            "Result": e.get("status", ""),
            "Explanation": e.get("explanation", ""),
            "Workflow": e.get("workflow", ""),
        }
        for e in filtered
    ])
    st.dataframe(df, width="stretch", hide_index=True)

    # Export controls
    e1, e2, _ = st.columns([1, 1, 2])
    with e1:
        st.download_button(
            "⬇️ Export CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="ringforge_audit_log.csv",
            mime="text/csv",
            width="stretch",
        )
    with e2:
        jsonl_payload = "\n".join(json.dumps(e, ensure_ascii=False) for e in filtered)
        st.download_button(
            "⬇️ Export JSONL",
            data=jsonl_payload.encode("utf-8"),
            file_name="ringforge_audit_log.jsonl",
            mime="application/jsonl",
            width="stretch",
        )

    # Detailed cards for latest 10 filtered events
    with st.expander("Detailed Activity Inspector (Latest 10 matching events)", expanded=False):
        for e in filtered[:10]:
            st.markdown(
                f"""
                <div class="rf-step-row">
                    <div>
                        <div class="rf-step-title">{html.escape(str(e.get('action', '')))} · <span style="font-weight:400;color:#64748B;">{html.escape(str(e.get('timestamp', '')))}</span></div>
                        <div class="rf-step-detail">
                            <b>Target:</b> <code>{html.escape(str(e.get('target', '')))}</code><br/>
                            <b>Explanation:</b> {html.escape(str(e.get('explanation', '')))}
                        </div>
                    </div>
                    <div style="text-align:right;flex-shrink:0;margin-left:10px;">
                        {status_pill(e.get('permission_decision', 'N/A'))}<br/>
                        <div style="height:4px;"></div>
                        {status_pill(e.get('status', 'INFO'))}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
