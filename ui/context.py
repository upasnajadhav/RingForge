"""Shared state and live workspace analysis helpers for UI pages."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

from core.discovery import discover_workspace
from core.models import resolve_report_paths
from core.permissions import build_adaptive_policy
from core.planner import extract_assignments
from core.report_generator import classify_assignment
from core.research_organizer import scan_research_folder
from core.state_store import StateStore


def get_store() -> StateStore:
    if "state_store" not in st.session_state:
        st.session_state["state_store"] = StateStore()
    return st.session_state["state_store"]


def available_workspaces() -> List[str]:
    """Return built-in synthetic workspaces plus the persisted active workspace."""
    store = get_store()
    candidates = []
    for name in ("sample_workspace", "sample_workspace_alt", "sample_research_workspace"):
        if Path(name).exists():
            candidates.append(name)
    active = store.get_active_workspace()
    if active and active not in candidates:
        candidates.insert(0, active)
    return candidates or ["sample_workspace"]


def get_workspace_path() -> Path:
    return Path(get_store().get_active_workspace())


def inspect_active_workspace() -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], Optional[str]]:
    """Run live adaptive discovery + assignment extraction with persisted deadline decisions."""
    store = get_store()
    ws = get_workspace_path()
    if not ws.exists():
        return None, [], f"Workspace folder not found: {ws}"

    wf = store.get_active_workflow()
    pref_out = store.get_preferred_output_folder(ws) or wf.get("output_folder", "Reports")
    pref_tracker = store.get_preferred_tracker(ws)

    try:
        discovery = discover_workspace(ws, preferred_output_folder=pref_out)
        confirmed = store.get_confirmed_deadlines(ws)
        assignments = extract_assignments(
            ws,
            confirmed_decisions=confirmed,
            preferred_tracker=pref_tracker,
        )
        return discovery, assignments, None
    except Exception as exc:
        return None, [], str(exc)


def is_research_workflow(wf: Optional[Dict[str, Any]] = None) -> bool:
    workflow = wf if wf is not None else get_store().get_active_workflow()
    return workflow.get("workflow_type") == "research_organizer"


def inspect_research_workspace() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Run live read-only scan of the active workspace for Research Paper Organizer."""
    store = get_store()
    ws = get_workspace_path()
    if not ws.exists():
        return None, f"Workspace folder not found: {ws}"
    wf = store.get_active_workflow()
    out_folder = store.get_preferred_output_folder(ws) or wf.get("output_folder", "Reports")
    try:
        inv = scan_research_folder(
            ws,
            include_supporting=bool(wf.get("include_supporting_docs", True)),
            output_folder=out_folder,
        )
        return inv, None
    except Exception as exc:
        return None, str(exc)


def compute_summary_counts(assignments: List[Dict[str, Any]]) -> Dict[str, int]:
    today = date.today()
    counts = {
        "total": len(assignments),
        "completed": 0,
        "upcoming": 0,
        "overdue": 0,
        "unconfirmed": 0,
        "pending_review": 0,
    }
    for item in assignments:
        cls = classify_assignment(item, today)
        if cls == "COMPLETED":
            counts["completed"] += 1
        elif cls == "UPCOMING":
            counts["upcoming"] += 1
        elif cls == "OVERDUE":
            counts["overdue"] += 1
        else:
            counts["unconfirmed"] += 1

        if item.get("deadline_issue") and not item.get("deadline_confirmed"):
            counts["pending_review"] += 1
    return counts


def get_active_paths_and_policy(discovery: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    store = get_store()
    ws = get_workspace_path()
    wf = store.get_active_workflow()
    pref_out = store.get_preferred_output_folder(ws)
    if pref_out:
        output_folder = pref_out
    elif discovery and discovery["folder_mapping"]["suggested_output_folder"]:
        output_folder = discovery["folder_mapping"]["suggested_output_folder"]
    else:
        output_folder = wf.get("output_folder", "Reports")

    paths = resolve_report_paths(ws, output_folder, wf.get("report_filename", "weekly_report.pdf"))
    readable = discovery["folder_mapping"]["readable_folders"] if discovery else None
    policy = build_adaptive_policy(wf, discovered_read_folders=readable, output_folder=output_folder)
    return {
        "workflow": wf,
        "output_folder": output_folder,
        "paths": paths,
        "policy": policy,
    }
