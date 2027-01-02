"""RingForge modern SaaS visual theme (deep navy sidebar, light canvas, guaranteed WCAG button contrast)."""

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
    --rf-border: #D5DCE6;
    --rf-border-strong: #94A3B8;
    --rf-text: #0F172A;
    --rf-text-soft: #334155;
    --rf-muted: #64748B;
    --rf-indigo: #4338CA;
    --rf-indigo-bright: #4F46E5;
    --rf-violet: #6D28D9;
    --rf-green: #047857;
    --rf-blue: #1D4ED8;
    --rf-amber: #B45309;
    --rf-red: #B91C1C;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stHeader"] {
    background-color: var(--rf-surface) !important;
    color: var(--rf-text) !important;
}

[data-testid="stAppViewContainer"] .main {
    color: var(--rf-text) !important;
}

/* Main container spacing */
.block-container {
    padding-top: 1.4rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px !important;
}

/* Ensure main content headings & labels stay crisp dark */
[data-testid="stAppViewContainer"] .main h1,
[data-testid="stAppViewContainer"] .main h2,
[data-testid="stAppViewContainer"] .main h3,
[data-testid="stAppViewContainer"] .main h4,
[data-testid="stAppViewContainer"] .main p,
[data-testid="stAppViewContainer"] .main label,
[data-testid="stAppViewContainer"] .main .stMarkdown {
    color: var(--rf-text);
}

[data-testid="stAppViewContainer"] .main code {
    background-color: #EEF2FF !important;
    color: #3730A3 !important;
    padding: 0.1rem 0.36rem !important;
    border-radius: 5px !important;
    font-size: 0.84em !important;
    border: 1px solid #C7D2FE !important;
}

/* Hide default Streamlit footer/menu clutter */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}

/* ================= SIDEBAR (DEEP NAVY) ================= */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0B1220 0%, #111A2E 100%) !important;
    border-right: 1px solid rgba(148, 163, 184, 0.18) !important;
}

section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] .stCaption {
    color: #E2E8F0 !important;
}

/* Sidebar radio navigation */
section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label {
    padding: 0.46rem 0.72rem !important;
    border-radius: 0.55rem !important;
    margin-bottom: 0.15rem !important;
    border: 1px solid transparent !important;
    transition: background-color 0.15s ease, border-color 0.15s ease !important;
    font-size: 0.89rem !important;
    font-weight: 500 !important;
    cursor: pointer !important;
}

section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:hover {
    background-color: rgba(99, 102, 241, 0.22) !important;
    border-color: rgba(129, 140, 248, 0.35) !important;
}

section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:has(input:checked),
section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label[data-checked="true"] {
    background: linear-gradient(90deg, rgba(79,70,229,0.45), rgba(109,40,217,0.3)) !important;
    border-left: 3px solid #A5B4FC !important;
    font-weight: 600 !important;
}

section[data-testid="stSidebar"] hr {
    border-color: rgba(148, 163, 184, 0.22) !important;
    margin: 0.85rem 0 !important;
}

/* Sidebar selectbox — dark translucent field with readable white text */
section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] > div {
    background-color: #1E293B !important;
    border: 1px solid rgba(148, 163, 184, 0.42) !important;
    border-radius: 8px !important;
}
section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] > div *,
section[data-testid="stSidebar"] .stSelectbox svg {
    color: #F8FAFC !important;
    fill: #F8FAFC !important;
}

/* Dropdown popover menus rendered at body level — force high contrast light surface */
div[data-baseweb="popover"] ul[role="listbox"],
div[data-baseweb="menu"] {
    background-color: #FFFFFF !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 10px !important;
    box-shadow: 0 12px 28px rgba(15, 23, 42, 0.16) !important;
}
div[data-baseweb="popover"] li[role="option"],
div[data-baseweb="menu"] [role="option"] {
    color: #0F172A !important;
    background-color: #FFFFFF !important;
    font-size: 0.88rem !important;
}
div[data-baseweb="popover"] li[role="option"]:hover,
div[data-baseweb="popover"] li[aria-selected="true"] {
    background-color: #EEF2FF !important;
    color: #3730A3 !important;
}

/* ================= BRAND BLOCK ================= */
.rf-brand {
    padding: 0.35rem 0.2rem 0.85rem 0.2rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.2);
    margin-bottom: 0.9rem;
}
.rf-brand-title {
    font-size: 1.38rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #FFFFFF !important;
    display: flex;
    align-items: center;
    gap: 0.45rem;
}
.rf-brand-tag {
    font-size: 0.78rem;
    color: #C7D2FE !important;
    font-weight: 500;
    margin-top: 0.18rem;
}
.rf-brand-badge {
    display: inline-block;
    margin-top: 0.48rem;
    padding: 0.18rem 0.56rem;
    border-radius: 999px;
    background: rgba(99, 102, 241, 0.28);
    border: 1px solid rgba(165, 180, 252, 0.45);
    font-size: 0.67rem;
    font-weight: 700;
    color: #E0E7FF !important;
    letter-spacing: 0.03em;
}

/* ================= HERO BANNER ================= */
.rf-hero {
    background: linear-gradient(125deg, #0F172A 0%, #1E1B4B 60%, #312E81 100%);
    border-radius: 16px;
    padding: 1.55rem 1.85rem;
    color: #FFFFFF;
    margin-bottom: 1.25rem;
    box-shadow: 0 12px 26px -12px rgba(15, 23, 42, 0.38);
    border: 1px solid rgba(129, 140, 248, 0.26);
}
.rf-hero-kicker {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #C7D2FE;
    margin-bottom: 0.38rem;
}
.rf-hero-title {
    font-size: 1.75rem;
    font-weight: 800;
    letter-spacing: -0.025em;
    color: #FFFFFF;
    margin: 0;
    line-height: 1.2;
}
.rf-hero-tag {
    font-size: 1.02rem;
    font-weight: 600;
    color: #A5B4FC;
    margin-top: 0.2rem;
}
.rf-hero-sub {
    font-size: 0.91rem;
    color: #E2E8F0;
    margin-top: 0.45rem;
    line-height: 1.5;
    max-width: 900px;
}

/* ================= PAGE HEADER ================= */
.rf-page-header {
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-left: 4px solid var(--rf-indigo-bright);
    border-radius: 12px;
    padding: 1.05rem 1.35rem;
    margin-bottom: 1.2rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.rf-page-title {
    font-size: 1.38rem;
    font-weight: 800;
    color: var(--rf-text);
    margin: 0;
    letter-spacing: -0.02em;
}
.rf-page-sub {
    font-size: 0.87rem;
    color: var(--rf-muted);
    margin-top: 0.24rem;
    line-height: 1.45;
}

/* ================= KPI CARDS ================= */
.rf-kpi {
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 13px;
    padding: 1rem 1.15rem;
    box-shadow: 0 2px 5px rgba(15, 23, 42, 0.04);
    position: relative;
    overflow: hidden;
    height: 100%;
    margin-bottom: 0.25rem;
}
.rf-kpi::before {
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3.5px;
    background: var(--kpi-color, #4F46E5);
}
.rf-kpi-label {
    font-size: 0.71rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #475569;
}
.rf-kpi-value {
    font-size: 1.95rem;
    font-weight: 800;
    color: var(--rf-text);
    line-height: 1.15;
    margin-top: 0.35rem;
}
.rf-kpi-foot {
    font-size: 0.76rem;
    color: var(--rf-muted);
    margin-top: 0.26rem;
}

/* ================= SURFACE CARDS ================= */
.rf-card {
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 13px;
    padding: 1.12rem 1.25rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}
.rf-card-title {
    font-size: 0.99rem;
    font-weight: 700;
    color: var(--rf-text);
    margin-bottom: 0.3rem;
}
.rf-card-meta {
    font-size: 0.83rem;
    color: var(--rf-text-soft);
    line-height: 1.55;
}

/* ================= PILL BADGES ================= */
.rf-pill {
    display: inline-block;
    padding: 0.19rem 0.62rem;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    line-height: 1.4;
    white-space: nowrap;
}
.rf-pill-green  { background: #ECFDF5; color: #065F46; border: 1px solid #6EE7B7; }
.rf-pill-blue   { background: #EFF6FF; color: #1E40AF; border: 1px solid #93C5FD; }
.rf-pill-amber  { background: #FFFBEB; color: #92400E; border: 1px solid #FCD34D; }
.rf-pill-red    { background: #FEF2F2; color: #991B1B; border: 1px solid #FCA5A5; }
.rf-pill-indigo { background: #EEF2FF; color: #3730A3; border: 1px solid #A5B4FC; }
.rf-pill-slate  { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }

/* ================= LIFECYCLE STEPPER ================= */
.rf-lifecycle {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    align-items: center;
    margin-top: 0.9rem;
}
.rf-stage {
    padding: 0.28rem 0.66rem;
    border-radius: 7px;
    font-size: 0.69rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    background: rgba(255, 255, 255, 0.14);
    color: #F1F5F9;
    border: 1px solid rgba(199, 210, 254, 0.38);
}
.rf-stage-active {
    background: #4F46E5;
    color: #FFFFFF;
    border-color: #A5B4FC;
}
.rf-stage-done {
    background: #059669;
    color: #FFFFFF;
    border-color: #6EE7B7;
}
.rf-stage-arrow {
    color: #A5B4FC;
    font-weight: 700;
    font-size: 0.78rem;
}

/* Light-background lifecycle bar (used on Import & Export, etc.) */
.rf-stage-bar-light {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    align-items: center;
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 11px;
    padding: 0.65rem 0.9rem;
    margin-bottom: 1rem;
}
.rf-stage-light {
    padding: 0.24rem 0.6rem;
    border-radius: 7px;
    font-size: 0.7rem;
    font-weight: 700;
    background: #F1F5F9;
    color: #475569;
    border: 1px solid #CBD5E1;
}
.rf-stage-light-done {
    background: #ECFDF5;
    color: #065F46;
    border: 1px solid #6EE7B7;
}
.rf-stage-light-active {
    background: #EEF2FF;
    color: #3730A3;
    border: 1px solid #818CF8;
}

/* ================= BULLETPROOF HIGH-CONTRAST BUTTONS ================= */
/* Primary buttons (standard, download, form submit) */
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"],
.stDownloadButton > button[kind="primary"],
.stDownloadButton > button[data-testid="stBaseButton-primary"],
.stFormSubmitButton > button[kind="primary"],
.stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(135deg, #4338CA 0%, #5B21B6 100%) !important;
    color: #FFFFFF !important;
    border: 1px solid #3730A3 !important;
    border-radius: 9px !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    min-height: 2.5rem !important;
    padding: 0.45rem 1rem !important;
    box-shadow: 0 2px 8px rgba(67, 56, 202, 0.28) !important;
    transition: transform 0.1s ease, box-shadow 0.15s ease, background 0.15s ease !important;
}

.stButton > button[kind="primary"] *,
.stButton > button[data-testid="stBaseButton-primary"] *,
.stDownloadButton > button[kind="primary"] *,
.stDownloadButton > button[data-testid="stBaseButton-primary"] *,
.stFormSubmitButton > button[kind="primary"] *,
.stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"] * {
    color: #FFFFFF !important;
}

.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover,
.stDownloadButton > button[data-testid="stBaseButton-primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    background: linear-gradient(135deg, #3730A3 0%, #4C1D95 100%) !important;
    border-color: #312E81 !important;
    box-shadow: 0 4px 12px rgba(67, 56, 202, 0.36) !important;
    color: #FFFFFF !important;
}

.stButton > button[kind="primary"]:active,
.stButton > button[data-testid="stBaseButton-primary"]:active,
.stFormSubmitButton > button[data-testid="stBaseButton-primaryFormSubmit"]:active {
    transform: translateY(1px) !important;
}

/* Secondary buttons (standard, download, form submit) */
.stButton > button[kind="secondary"],
.stButton > button[data-testid="stBaseButton-secondary"],
.stDownloadButton > button[kind="secondary"],
.stDownloadButton > button[data-testid="stBaseButton-secondary"],
.stFormSubmitButton > button[kind="secondary"],
.stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"],
.stButton > button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]),
.stDownloadButton > button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border: 1.5px solid #94A3B8 !important;
    border-radius: 9px !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    min-height: 2.5rem !important;
    padding: 0.45rem 1rem !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06) !important;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease !important;
}

.stButton > button[kind="secondary"] *,
.stButton > button[data-testid="stBaseButton-secondary"] *,
.stDownloadButton > button[kind="secondary"] *,
.stDownloadButton > button[data-testid="stBaseButton-secondary"] *,
.stFormSubmitButton > button[kind="secondary"] *,
.stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"] * {
    color: #0F172A !important;
}

.stButton > button[kind="secondary"]:hover,
.stButton > button[data-testid="stBaseButton-secondary"]:hover,
.stDownloadButton > button[kind="secondary"]:hover,
.stDownloadButton > button[data-testid="stBaseButton-secondary"]:hover,
.stFormSubmitButton > button[kind="secondary"]:hover,
.stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    background-color: #EEF2FF !important;
    border-color: #4F46E5 !important;
    color: #312E81 !important;
}

.stButton > button[kind="secondary"]:hover *,
.stButton > button[data-testid="stBaseButton-secondary"]:hover *,
.stDownloadButton > button[kind="secondary"]:hover *,
.stFormSubmitButton > button[data-testid="stBaseButton-secondaryFormSubmit"]:hover * {
    color: #312E81 !important;
}

/* Focus outlines for keyboard accessibility */
.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
.stFormSubmitButton > button:focus-visible {
    outline: 3px solid #818CF8 !important;
    outline-offset: 2px !important;
}

/* Disabled buttons — clearly muted, still readable */
.stButton > button:disabled,
.stDownloadButton > button:disabled,
.stFormSubmitButton > button:disabled {
    background: #E2E8F0 !important;
    color: #475569 !important;
    border: 1.5px solid #CBD5E1 !important;
    box-shadow: none !important;
    cursor: not-allowed !important;
    opacity: 0.92 !important;
}
.stButton > button:disabled *,
.stDownloadButton > button:disabled *,
.stFormSubmitButton > button:disabled * {
    color: #475569 !important;
}

/* ================= INPUTS, SELECTS, TABS, UPLOADER ================= */
[data-testid="stAppViewContainer"] .main .stTextInput input,
[data-testid="stAppViewContainer"] .main .stTextArea textarea,
[data-testid="stAppViewContainer"] .main .stSelectbox [data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border: 1.5px solid #CBD5E1 !important;
    border-radius: 8px !important;
}
[data-testid="stAppViewContainer"] .main .stTextInput input:focus,
[data-testid="stAppViewContainer"] .main .stTextArea textarea:focus {
    border-color: #4F46E5 !important;
    box-shadow: 0 0 0 2px rgba(79, 70, 229, 0.16) !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.5rem !important;
    border-bottom: 1.5px solid #CBD5E1 !important;
}
.stTabs button[data-baseweb="tab"] {
    background-color: #FFFFFF !important;
    color: #334155 !important;
    border: 1px solid #CBD5E1 !important;
    border-bottom: none !important;
    border-radius: 9px 9px 0 0 !important;
    padding: 0.5rem 1rem !important;
    font-weight: 600 !important;
}
.stTabs button[data-baseweb="tab"][aria-selected="true"] {
    background-color: #EEF2FF !important;
    color: #3730A3 !important;
    border-color: #818CF8 !important;
}

/* File uploader button contrast */
[data-testid="stFileUploader"] section {
    background-color: #FFFFFF !important;
    border: 1.5px dashed #94A3B8 !important;
    border-radius: 12px !important;
}
[data-testid="stFileUploader"] button {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border: 1.5px solid #64748B !important;
    font-weight: 600 !important;
}

/* Expanders & Bordered containers */
div[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid var(--rf-border) !important;
    border-radius: 12px !important;
    overflow: hidden;
    margin-bottom: 0.65rem;
}
div[data-testid="stExpander"] summary {
    color: #0F172A !important;
    font-weight: 600 !important;
}

/* Execution / Activity rows */
.rf-step-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    background: #FFFFFF;
    border: 1px solid var(--rf-border);
    border-radius: 10px;
    padding: 0.68rem 0.95rem;
    margin-bottom: 0.48rem;
}
.rf-step-title {
    font-weight: 600;
    font-size: 0.88rem;
    color: var(--rf-text);
}
.rf-step-detail {
    font-size: 0.8rem;
    color: var(--rf-muted);
    margin-top: 0.14rem;
    line-height: 1.4;
}

/* Responsive adjustments */
@media (max-width: 900px) {
    .block-container {
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }
    .rf-hero {
        padding: 1.15rem 1.2rem;
    }
    .rf-hero-title {
        font-size: 1.38rem;
    }
    .rf-kpi-value {
        font-size: 1.55rem;
    }
    .rf-step-row {
        flex-direction: column;
        align-items: flex-start;
    }
}
</style>
"""


def inject_theme() -> None:
    """Apply RingForge's global visual theme."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
