"""Structured persistent audit logging with legacy TXT compatibility."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

LEGACY_AUDIT_FILE = Path("reports") / "audit_log.txt"
STRUCTURED_AUDIT_FILE = Path("data") / "audit_log.jsonl"

_LEGACY_LINE_RE = re.compile(
    r"^\[(?P<timestamp>[^\]]+)\]\s*"
    r"Action:\s*(?P<action>[^|]+?)\s*\|\s*"
    r"Target:\s*(?P<target>[^|]+?)\s*\|\s*"
    r"Status:\s*(?P<status>[^|]+?)\s*\|\s*"
    r"Details:\s*(?P<message>.*)$"
)


def _infer_decision(status: str, action: str) -> str:
    st = status.upper().strip()
    act = action.lower().strip()
    if st in ("BLOCKED", "DENIED"):
        return "DENIED"
    if "approval" in act or "approve" in act or st == "APPROVED":
        return "APPROVED"
    if act in ("overwrite", "restore", "backup", "report generation", "delete", "read", "write"):
        return "ALLOWED" if st in ("SUCCESS", "ALLOWED") else "DENIED"
    return "N/A"


def log_action(
    action: str,
    target: str,
    status: str,
    message: str,
    permission_decision: Optional[str] = None,
    workflow_name: Optional[str] = None,
    audit_file: Optional[Path] = None,
    legacy_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Append a structured audit event (JSONL) and legacy readable TXT line."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    decision = permission_decision or _infer_decision(status, action)

    record: Dict[str, Any] = {
        "timestamp": timestamp,
        "action": str(action),
        "target": str(target),
        "permission_decision": str(decision),
        "status": str(status).upper(),
        "explanation": str(message),
        "workflow": workflow_name or "Weekly Academic Progress Report Ring",
        "source": "structured",
    }

    jsonl_path = Path(audit_file) if audit_file is not None else STRUCTURED_AUDIT_FILE
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    txt_path = Path(legacy_file) if legacy_file is not None else LEGACY_AUDIT_FILE
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    entry = (
        f"[{timestamp}] "
        f"Action: {action} | "
        f"Target: {target} | "
        f"Permission: {decision} | "
        f"Status: {status} | "
        f"Details: {message}\n"
    )
    with txt_path.open("a", encoding="utf-8") as fh:
        fh.write(entry)

    return record


def load_audit_entries(
    audit_file: Optional[Path] = None,
    legacy_file: Optional[Path] = None,
    include_legacy: bool = True,
) -> List[Dict[str, Any]]:
    """Load structured audit events and optionally older legacy TXT log entries."""
    jsonl_path = Path(audit_file) if audit_file is not None else STRUCTURED_AUDIT_FILE
    txt_path = Path(legacy_file) if legacy_file is not None else LEGACY_AUDIT_FILE

    entries: List[Dict[str, Any]] = []
    seen_fingerprints = set()

    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                fp = (rec.get("timestamp"), rec.get("action"), rec.get("target"), rec.get("status"))
                seen_fingerprints.add(fp)
                entries.append(rec)
            except json.JSONDecodeError:
                continue

    if include_legacy and txt_path.exists():
        for line in txt_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or "Permission:" in line:
                continue
            match = _LEGACY_LINE_RE.match(line)
            if not match:
                continue
            ts = match.group("timestamp").strip()
            act = match.group("action").strip()
            tgt = match.group("target").strip()
            st = match.group("status").strip().upper()
            msg = match.group("message").strip()
            fp = (ts, act, tgt, st)
            if fp in seen_fingerprints:
                continue
            entries.append({
                "timestamp": ts,
                "action": act,
                "target": tgt,
                "permission_decision": _infer_decision(st, act),
                "status": st,
                "explanation": msg,
                "workflow": "Legacy Prototype",
                "source": "legacy",
            })

    entries.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    return entries


def filter_audit_entries(
    entries: List[Dict[str, Any]],
    search: str = "",
    action_filter: str = "All",
    status_filter: str = "All",
    decision_filter: str = "All",
) -> List[Dict[str, Any]]:
    """Filter audit log entries by keyword, action, status, or permission decision."""
    q = search.strip().lower()
    out: List[Dict[str, Any]] = []
    for entry in entries:
        if action_filter != "All" and entry.get("action", "") != action_filter:
            continue
        if status_filter != "All" and entry.get("status", "").upper() != status_filter.upper():
            continue
        if decision_filter != "All" and entry.get("permission_decision", "").upper() != decision_filter.upper():
            continue
        if q:
            haystack = " ".join(str(entry.get(k, "")) for k in (
                "timestamp", "action", "target", "permission_decision", "status", "explanation", "workflow"
            )).lower()
            if q not in haystack:
                continue
        out.append(entry)
    return out
