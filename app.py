"""RingForge — Portable, Adaptive, Permission-Controlled Agentic Workflows.

Entry point for the Streamlit multi-screen dashboard.
INCURSION 2027 · Track: Rogue Protocol RP-3
"""

from __future__ import annotations

import streamlit as st

from core.models import APP_NAME, APP_TAGLINE, COMPETITION_LABEL
from ui.context import available_workspaces, get_store, get_workspace_path
from ui.pages import (
    audit_page,
    builder,
    dashboard,
    deadlines_page,
    discovery_page,
    execution_page,
    permissions_page,
    reports_page,
    transfer_page,
    workflows,
)
from ui.theme import inject_theme

st.set_page_config(
    page_title=f"{APP_NAME} — {APP_TAGLINE}",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme()

PAGES = [
    ("Dashboard", "📊 Dashboard", dashboard.render),
    ("My Workflows", "🧩 My Workflows", workflows.render),
    ("Workflow Builder", "🛠️ Workflow Builder", builder.render),
    ("File Discovery", "🔍 File Discovery", discovery_page.render),
    ("Deadline Review", "🗓️ Deadline Review", deadlines_page.render),
    ("Permissions", "🛡️ Permissions", permissions_page.render),
    ("Execution", "🚀 Execution", execution_page.render),
    ("Reports", "📄 Reports & Backups", reports_page.render),
    ("Audit", "🧾 Audit Log", audit_page.render),
    ("Import & Export", "📦 Import & Export", transfer_page.render),
]

PAGE_KEYS = [p[0] for p in PAGES]
PAGE_LABELS = {p[0]: p[1] for p in PAGES}
PAGE_RENDERERS = {p[0]: p[2] for p in PAGES}

# Handle cross-page navigation triggered by quick action buttons
if "nav_target" in st.session_state:
    target = st.session_state.pop("nav_target")
    if target in PAGE_KEYS:
        st.session_state["sidebar_nav"] = target

if "sidebar_nav" not in st.session_state or st.session_state["sidebar_nav"] not in PAGE_KEYS:
    st.session_state["sidebar_nav"] = "Dashboard"

store = get_store()
active_wf = store.get_active_workflow()
current_ws = get_workspace_path()

with st.sidebar:
    st.markdown(
        f"""
        <div class="rf-brand">
            <div class="rf-brand-title">⚙️ {APP_NAME}</div>
            <div class="rf-brand-tag">{APP_TAGLINE}</div>
            <div class="rf-brand-badge">INCURSION 2027 · RP-3</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    selected_page = st.radio(
        "Navigation",
        PAGE_KEYS,
        format_func=lambda k: PAGE_LABELS[k],
        key="sidebar_nav",
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("**Active Workspace**")
    ws_options = available_workspaces()
    ws_str = str(current_ws)
    chosen_ws = st.selectbox(
        "Workspace",
        ws_options,
        index=ws_options.index(ws_str) if ws_str in ws_options else 0,
        label_visibility="collapsed",
    )
    if chosen_ws != ws_str:
        store.set_active_workspace(chosen_ws)
        st.session_state.pop("last_execution_result", None)
        st.rerun()

    st.markdown("**Active Ring**")
    st.caption(f"{active_wf.get('name')} (v{active_wf.get('version')})")

    st.divider()
    st.caption("All demo workspace files are synthetic.")
    st.caption(COMPETITION_LABEL)

PAGE_RENDERERS[selected_page]()
