"""RingForge modern SaaS visual theme (deep navy sidebar, clean surfaces, indigo/violet accents)."""

from __future__ import annotations

import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --rf-navy: #0B1220;
    --rf-navy-mid: #131D33;
    --rf-surface: #F4F6FB;
    --rf-card: #FFFFFF;
    --rf-border: #E2E8F0;
    --rf-text: #0F172A;
    --rf-muted: #64748B;
    --rf-indigo: #4F46E5;
    --rf-violet: #7C3AED;
    --rf-green: #059669;
    --rf-blue: #2563EB;
    --rf-amber: #D97706;
    --rf-red: #DC2626;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.stApp {
    background-color: var(--rf-surface);
    color: var(--rf-text);
}

/* Main container spacing */
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px !important;
}

/* Hide default Streamlit footer/branding clutter */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}

/* Deep Navy Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0B1220 0%, #111A2E 100%) !important;
    border-right: 1px solid rgba(148, 163, 184, 0.14) !important;
}

section[data-testid="stSidebar"] * {
    color: #E2E8F0 !important;
}

section[data-testid="stSidebar"] .stRadio label {
    padding: 0.42rem 0.65rem !important;
    border-radius: 0.55rem !important;
    margin-bottom: 0.12rem !important;
    transition: background-color 0.15s ease, color 0.15s ease;
    font-size: 0.89rem !important;
    font-weight: 500 !important;
}

section[data-testid="stSidebar"] .stRadio label:hover {
    background-color: rgba(99, 102, 241, 0.16) !important;
}

section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label[data-checked="true"],
section[data-testid="stSidebar"] .stRadio div[aria-checked="true"] {
    background: linear-gradient(90deg, rgba(79,70,229,0.35), rgba(124,58,237,0.22)) !important;
    border-left: 3px solid #818CF8 !important;
}

section[data-testid="stSidebar"] hr {
    border-color: rgba(148, 163, 184, 0.18) !important;
}

section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] > div {
    background-color: rgba(255,255,255,0.08) !important;
    border-color: rgba(148, 163, 184, 0.28) !important;
}

section[data-testid="stSidebar"] code {
    background-color: rgba(15, 23, 42, 0.65) !important;
    color: #A5B4FC !important;
    border-radius: 6px;
}

/* Brand block in sidebar */
.rf-brand {
    padding: 0.35rem 0.25rem 0.75rem 0.25rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.18);
    margin-bottom: 0.85rem;
}
.rf-brand-title {
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #FFFFFF !important;
    display: flex;
    align-items: center;
    gap: 0.45rem;
}
.rf-brand-tag {
    font-size: 0.76rem;
    color: #A5B4FC !important;
    font-weight: 500;
    margin-top: 0.15rem;
}
.rf-brand-badge {
    display: inline-block;
    margin-top: 0.45rem;
    padding: 0.16rem 0.5rem;
    border-radius: 999px;
    background: rgba(99, 102, 241, 0.2);
    border: 1px solid rgba(129, 140, 248, 0.35);
    font-size: 0.66rem;
    font-weight: 600;
    color: #C7D2FE !important;
    letter-spacing: 0.03em;
}

/* Hero Banner */
.rf-hero {
    background: linear-gradient(125deg, #0F172A 0%, #1E1B4B 58%, #312E81 100%);
    border-radius: 16px;
    padding: 1.5rem 1.85rem;
    color: #FFFFFF;
    margin-bottom: 1.2rem;
    box-shadow: 0 12px 28px -12px rgba(15, 23, 42, 0.35);
    border: 1px solid rgba(129, 140, 248, 0.22);
}
.rf-hero-kicker {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #A5B4FC;
    margin-bottom: 0.35rem;
}
.rf-hero-title {
    font-size: 1.7rem;
    font-weight: 800;
    letter-spacing: -0.025em;
    color: #FFFFFF;
    margin: 0;
    line-height: 1.2;
}
.rf-hero-sub {
    font-size: 0.92rem;
    color: #CBD5E1;
    margin-top: 0.4rem;
    line-height: 1.45;
}

/* Page header */
.rf-page-header {
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-left: 4px solid var(--rf-indigo);
    border-radius: 12px;
    padding: 1rem 1.35rem;
    margin-bottom: 1.15rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.rf-page-title {
    font-size: 1.35rem;
    font-weight: 800;
    color: var(--rf-text);
    margin: 0;
    letter-spacing: -0.02em;
}
.rf-page-sub {
    font-size: 0.86rem;
    color: var(--rf-muted);
    margin-top: 0.22rem;
}

/* KPI Cards */
.rf-kpi {
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 14px;
    padding: 1rem 1.15rem;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.035);
    position: relative;
    overflow: hidden;
    height: 100%;
}
.rf-kpi::before {
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3.5px;
    background: var(--kpi-color, #4F46E5);
}
.rf-kpi-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--rf-muted);
}
.rf-kpi-value {
    font-size: 1.9rem;
    font-weight: 800;
    color: var(--rf-text);
    line-height: 1.15;
    margin-top: 0.35rem;
}
.rf-kpi-foot {
    font-size: 0.76rem;
    color: var(--rf-muted);
    margin-top: 0.25rem;
}

/* Surface Cards */
.rf-card {
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 14px;
    padding: 1.15rem 1.25rem;
    margin-bottom: 0.9rem;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.035);
}
.rf-card-title {
    font-size: 0.98rem;
    font-weight: 700;
    color: var(--rf-text);
    margin-bottom: 0.3rem;
}
.rf-card-meta {
    font-size: 0.8rem;
    color: var(--rf-muted);
}

/* Pill badges */
.rf-pill {
    display: inline-block;
    padding: 0.18rem 0.62rem;
    border-radius: 999px;
    font-size: 0.71rem;
    font-weight: 700;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    line-height: 1.4;
}
.rf-pill-green  { background: #ECFDF5; color: #047857; border: 1px solid #A7F3D0; }
.rf-pill-blue   { background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE; }
.rf-pill-amber  { background: #FFFBEB; color: #B45309; border: 1px solid #FDE68A; }
.rf-pill-red    { background: #FEF2F2; color: #B91C1C; border: 1px solid #FECACA; }
.rf-pill-indigo { background: #EEF2FF; color: #4338CA; border: 1px solid #C7D2FE; }
.rf-pill-slate  { background: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; }

/* Lifecycle stepper */
.rf-lifecycle {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    align-items: center;
    margin-top: 0.8rem;
}
.rf-stage {
    padding: 0.24rem 0.62rem;
    border-radius: 8px;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    background: rgba(255, 255, 255, 0.11);
    color: #E0E7FF;
    border: 1px solid rgba(165, 180, 252, 0.28);
}
.rf-stage-arrow {
    color: #818CF8;
    font-weight: 700;
    font-size: 0.72rem;
}

/* Buttons polish */
.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #4F46E5 0%, #6D28D9 100%) !important;
    border: none !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
    border-radius: 9px !important;
    box-shadow: 0 4px 12px rgba(79, 70, 229, 0.26) !important;
}
.stButton > button[kind="primary"]:hover {
    opacity: 0.94 !important;
    box-shadow: 0 6px 16px rgba(79, 70, 229, 0.34) !important;
}
.stButton > button[kind="secondary"],
.stDownloadButton > button {
    border-radius: 9px !important;
    font-weight: 600 !important;
    border: 1px solid #CBD5E1 !important;
}

/* Clean dataframe & expander borders */
div[data-testid="stExpander"] {
    background: #FFFFFF;
    border: 1px solid var(--rf-border) !important;
    border-radius: 12px !important;
    overflow: hidden;
}

/* Execution step rows */
.rf-step-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 10px;
    padding: 0.65rem 0.95rem;
    margin-bottom: 0.45rem;
}
.rf-step-title {
    font-weight: 600;
    font-size: 0.88rem;
    color: var(--rf-text);
}
.rf-step-detail {
    font-size: 0.8rem;
    color: var(--rf-muted);
    margin-top: 0.1rem;
}
</style>
"""


def inject_theme() -> None:
    """Apply RingForge's global visual theme."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
