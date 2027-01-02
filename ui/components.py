"""Reusable UI components for RingForge."""

from __future__ import annotations

import html
from typing import List, Optional

import streamlit as st


def page_header(title: str, subtitle: str, badge: Optional[str] = None) -> None:
    badge_html = (
        f' <span class="rf-pill rf-pill-indigo" style="vertical-align:middle;margin-left:8px;">'
        f'{html.escape(badge)}</span>'
        if badge else ""
    )
    st.markdown(
        f"""
        <div class="rf-page-header">
            <div class="rf-page-title">{html.escape(title)}{badge_html}</div>
            <div class="rf-page-sub">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def hero_banner(
    kicker: str,
    title: str,
    subtitle: str,
    show_lifecycle: bool = False,
    tagline: Optional[str] = None,
) -> None:
    tagline_html = f'<div class="rf-hero-tag">{html.escape(tagline)}</div>' if tagline else ""
    lifecycle_html = ""
    if show_lifecycle:
        stages = ["CREATE", "CONFIGURE", "PACKAGE", "SHARE", "INSTALL", "APPROVE", "EXECUTE", "AUDIT"]
        chips = []
        for idx, stage in enumerate(stages):
            chips.append(f'<span class="rf-stage">{stage}</span>')
            if idx < len(stages) - 1:
                chips.append('<span class="rf-stage-arrow">→</span>')
        lifecycle_html = f'<div class="rf-lifecycle">{"".join(chips)}</div>'

    st.markdown(
        f"""
        <div class="rf-hero">
            <div class="rf-hero-kicker">{html.escape(kicker)}</div>
            <div class="rf-hero-title">{html.escape(title)}</div>
            {tagline_html}
            <div class="rf-hero-sub">{html.escape(subtitle)}</div>
            {lifecycle_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def stage_bar(stages: List[str], completed_count: int = 0, active_index: int = -1) -> None:
    """Render a compact horizontal stage tracker on light backgrounds."""
    chips = []
    for idx, label in enumerate(stages):
        if idx < completed_count:
            cls = "rf-stage-light rf-stage-light-done"
            prefix = "✓ "
        elif idx == active_index:
            cls = "rf-stage-light rf-stage-light-active"
            prefix = "● "
        else:
            cls = "rf-stage-light"
            prefix = ""
        chips.append(f'<span class="{cls}">{prefix}{html.escape(label)}</span>')
        if idx < len(stages) - 1:
            chips.append('<span style="color:#94A3B8;font-weight:700;">→</span>')
    st.markdown(f'<div class="rf-stage-bar-light">{"".join(chips)}</div>', unsafe_allow_html=True)


def kpi_card(label: str, value: str | int, footnote: str = "", color: str = "#4F46E5") -> None:
    st.markdown(
        f"""
        <div class="rf-kpi" style="--kpi-color: {color};">
            <div class="rf-kpi-label">{html.escape(str(label))}</div>
            <div class="rf-kpi-value">{html.escape(str(value))}</div>
            <div class="rf-kpi-foot">{html.escape(str(footnote))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(text: str) -> str:
    upper = str(text).strip().upper()
    if upper in ("COMPLETED", "SUCCESS", "ALLOWED", "APPROVED", "ACTIVE", "CONNECTED", "DONE", "VALID", "LOW", "INSTALLED", "PASS", "PASSED", "MEASURED", "AVAILABLE", "READY"):
        cls = "rf-pill-green"
    elif upper in ("UPCOMING", "INFO", "BUILT-IN", "MEDIUM", "NOT NEEDED", "READ", "WRITE", "READY TO SHARE"):
        cls = "rf-pill-blue"
    elif upper in ("OVERDUE", "BLOCKED", "DENIED", "FAILED", "ERROR", "INVALID", "HIGH", "DELETE", "FAIL"):
        cls = "rf-pill-red"
    elif upper in ("UNCONFIRMED", "APPROVAL REQUIRED", "PENDING", "NEEDS_REVIEW", "WARNING", "NOT_CONNECTED", "SKIPPED", "NO RUNS YET"):
        cls = "rf-pill-amber"
    elif upper in ("IMPORTED", "CUSTOM", "ENFORCED", "NO OVERWRITE"):
        cls = "rf-pill-indigo"
    else:
        cls = "rf-pill-slate"
    return f'<span class="rf-pill {cls}">{html.escape(str(text))}</span>'


def info_card(title: str, body_html: str, badge_text: Optional[str] = None) -> None:
    badge = status_pill(badge_text) if badge_text else ""
    st.markdown(
        f"""
        <div class="rf-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">
                <div class="rf-card-title" style="margin:0;">{html.escape(title)}</div>
                <div>{badge}</div>
            </div>
            <div class="rf-card-meta">{body_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def step_row(index: int, title: str, status: str, detail: str) -> None:
    st.markdown(
        f"""
        <div class="rf-step-row">
            <div>
                <div class="rf-step-title">{index}. {html.escape(title)}</div>
                <div class="rf-step-detail">{html.escape(detail)}</div>
            </div>
            <div>{status_pill(status)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def nav_button(target_page: str, label: str, key: str, btn_type: str = "secondary", width: str = "stretch") -> None:
    """Real navigation button that switches the active sidebar screen."""
    if st.button(label, key=key, type=btn_type, width=width):
        st.session_state["nav_target"] = target_page
        st.rerun()
