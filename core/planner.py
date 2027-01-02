"""Assignment extraction and comprehensive deadline validation for RingForge."""

from __future__ import annotations

import csv
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
]

PLACEHOLDER_DEADLINES = {
    "", "missing", "unconfirmed", "needs confirmation", "not available",
    "none", "n/a", "na", "tbd", "pending", "unknown", "-",
}

BACKUP_DIR_NAMES = {"backups", "backup", "archive", "archives"}
REPORT_DIR_NAMES = {"reports", "weekly reports", "output", "outputs", "exports"}
IGNORED_DIR_NAMES = {".git", "__pycache__", ".venv", "venv"}

NAME_KEYS = ("assignment", "title", "course", "subject")
DUE_KEYS = ("due date", "deadline", "due", "due_date", "submission date")
STATUS_KEYS = ("status", "state", "progress")
DESC_KEYS = ("description", "tasks", "task", "details", "notes", "summary")

CSV_SUBJECT_COLS = ("subject", "assignment", "course", "name", "title", "module")
CSV_DATE_COLS = ("deadline", "due date", "due_date", "due", "date", "target date")
CSV_STATUS_COLS = ("status", "state", "progress")


def normalize(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def assignment_key(name: str, filename: str) -> str:
    """Stable identifier for persisting user decisions across restarts and folder renames."""
    return f"{normalize(name)}::{filename.strip().lower()}"


def parse_date_string(value: Any) -> Optional[date]:
    """Parse common date formats into a datetime.date object, or None if invalid."""
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in PLACEHOLDER_DEADLINES:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def validate_date_input(value: str) -> Tuple[bool, Optional[str], str]:
    """Validate a user-entered deadline and normalize it to ISO YYYY-MM-DD."""
    text = (value or "").strip()
    if not text:
        return False, None, "Please enter a deadline before confirming."
    parsed = parse_date_string(text)
    if parsed is None:
        return (
            False,
            None,
            "Invalid date format. Please use YYYY-MM-DD (e.g., 2027-01-15) or DD/MM/YYYY.",
        )
    return True, parsed.isoformat(), f"Valid date: {parsed.isoformat()}"


def _get_first_field(details: Dict[str, str], keys: Tuple[str, ...]) -> str:
    for key in keys:
        if key in details:
            return details[key].strip()
    return ""


def _get_first_col(row: Dict[str, Any], candidates: Tuple[str, ...]) -> str:
    lower_map = {str(k).strip().lower(): ("" if v is None else str(v).strip()) for k, v in row.items() if k is not None}
    for col in candidates:
        if col in lower_map:
            return lower_map[col]
    return ""


def _dates_equal(a: str, b: str) -> bool:
    da = parse_date_string(a)
    db = parse_date_string(b)
    if da and db:
        return da == db
    return a.strip().lower() == b.strip().lower()


def find_matching_deadlines(assignment_name: str, deadline_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return all tracker rows matching an assignment name (supports ambiguity detection)."""
    name = normalize(assignment_name)
    if not name:
        return []
    matches: List[Dict[str, Any]] = []
    for row in deadline_rows:
        raw_subject = _get_first_col(row, CSV_SUBJECT_COLS)
        subject = normalize(raw_subject)
        if not subject:
            continue
        if subject == name or (len(subject) >= 3 and subject in name) or (len(name) >= 3 and name in subject):
            matches.append(row)
    return matches


def find_matching_deadline(assignment_name: str, deadline_rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return the first matching deadline row (preserves original API)."""
    matches = find_matching_deadlines(assignment_name, deadline_rows)
    return matches[0] if matches else None


def _is_backup_csv_name(filename: str) -> bool:
    stem_norm = re.sub(r"[\s_\-]+", " ", Path(filename).stem.lower()).strip()
    return bool(re.search(r"(^|\s)(backup|bak|archive|old|prev|copy)(\s|$)", stem_norm))


def extract_deadlines(workspace: Path | str) -> List[Dict[str, Any]]:
    """Extract rows from all active CSV deadline trackers (excluding backups)."""
    root = Path(workspace)
    deadline_rows: List[Dict[str, Any]] = []

    for csv_file in sorted(root.rglob("*.csv")):
        try:
            rel_parts = csv_file.relative_to(root).parts
        except ValueError:
            continue
        if any(p.lower() in IGNORED_DIR_NAMES or p.lower() in BACKUP_DIR_NAMES for p in rel_parts[:-1]):
            continue
        if _is_backup_csv_name(csv_file.name):
            continue
        try:
            with csv_file.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                for row in reader:
                    if not any((str(v or "").strip()) for v in row.values()):
                        continue
                    subject = _get_first_col(row, CSV_SUBJECT_COLS)
                    deadline = _get_first_col(row, CSV_DATE_COLS)
                    if not subject and not deadline:
                        continue
                    enriched = dict(row)
                    enriched.setdefault("Subject", subject)
                    enriched.setdefault("Deadline", deadline)
                    enriched.setdefault("Status", _get_first_col(row, CSV_STATUS_COLS))
                    enriched["_source_file"] = str(csv_file.relative_to(root)).replace("\\", "/")
                    deadline_rows.append(enriched)
        except (OSError, csv.Error, UnicodeDecodeError):
            continue

    return deadline_rows


def _is_scannable_assignment_file(file_path: Path, workspace: Path) -> bool:
    try:
        rel_parts = file_path.relative_to(workspace).parts
    except ValueError:
        return False
    lower_dirs = [p.lower() for p in rel_parts[:-1]]
    if any(p in IGNORED_DIR_NAMES or p in BACKUP_DIR_NAMES for p in lower_dirs):
        return False
    if any(p in REPORT_DIR_NAMES for p in lower_dirs):
        return False
    return True


def _parse_kv_fields(content: str) -> Dict[str, str]:
    details: Dict[str, str] = {}
    for line in content.splitlines():
        cleaned = line.strip()
        # Strip simple markdown bullet or bold formatting
        cleaned = re.sub(r"^[-*]\s+", "", cleaned)
        cleaned = cleaned.replace("**", "")
        if ":" in cleaned:
            key, value = cleaned.split(":", 1)
            norm_key = key.strip().lower()
            if norm_key and norm_key not in details:
                details[norm_key] = value.strip()
    return details


def extract_assignments(
    workspace_path: str | Path,
    confirmed_decisions: Optional[Dict[str, Dict[str, Any]]] = None,
    preferred_tracker: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Extract assignments and validate deadlines across all 8 RingForge scenarios.

    Args:
        workspace_path: Root path of the academic workspace.
        confirmed_decisions: Optional persisted dict mapping assignment_key -> decision dict.
        preferred_tracker: Optional relative path of a user-selected CSV tracker when multiple exist.
    """
    workspace = Path(workspace_path)
    if not workspace.exists():
        raise FileNotFoundError(f"Workspace not found: {workspace}")

    confirmed_decisions = confirmed_decisions or {}
    assignments: List[Dict[str, Any]] = []
    all_deadline_rows = extract_deadlines(workspace)

    if preferred_tracker:
        filtered = [r for r in all_deadline_rows if r.get("_source_file") == preferred_tracker]
        deadline_rows = filtered if filtered else all_deadline_rows
    else:
        deadline_rows = all_deadline_rows

    tracker_sources = sorted({r.get("_source_file", "") for r in deadline_rows if r.get("_source_file")})

    candidate_files = sorted(
        list(workspace.rglob("*.txt")) + list(workspace.rglob("*.md"))
    )

    for file_path in candidate_files:
        if not file_path.is_file() or not _is_scannable_assignment_file(file_path, workspace):
            continue

        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        details = _parse_kv_fields(content)
        if not any(k in details for k in ("assignment",)):
            continue

        rel_path = str(file_path.relative_to(workspace)).replace("\\", "/")
        name = _get_first_field(details, NAME_KEYS) or file_path.stem
        key = assignment_key(name, file_path.name)

        text_deadline_raw = _get_first_field(details, DUE_KEYS)
        text_deadline_present = any(k in details for k in DUE_KEYS)
        text_deadline = "" if text_deadline_raw.lower() in PLACEHOLDER_DEADLINES else text_deadline_raw
        text_status = _get_first_field(details, STATUS_KEYS)
        task = _get_first_field(details, DESC_KEYS) or "Not specified"

        matching_rows = find_matching_deadlines(name, deadline_rows)
        distinct_csv_dates: List[Tuple[str, str]] = []
        seen_norm_dates = set()
        for row in matching_rows:
            d = _get_first_col(row, CSV_DATE_COLS).strip()
            src = row.get("_source_file", "tracker.csv")
            if d and d.lower() not in PLACEHOLDER_DEADLINES:
                parsed = parse_date_string(d)
                norm_d = parsed.isoformat() if parsed else d.lower()
                if norm_d not in seen_norm_dates:
                    seen_norm_dates.add(norm_d)
                    distinct_csv_dates.append((d, src))

        matching_row = matching_rows[0] if matching_rows else None
        csv_deadline = ""
        csv_status = ""
        csv_source_file = ""

        if matching_row:
            csv_deadline_raw = _get_first_col(matching_row, CSV_DATE_COLS)
            csv_deadline = "" if csv_deadline_raw.lower() in PLACEHOLDER_DEADLINES else csv_deadline_raw
            csv_status = _get_first_col(matching_row, CSV_STATUS_COLS)
            csv_source_file = matching_row.get("_source_file", "deadlines.csv")

        # Determine deadline issue (Scenarios A–H)
        deadline_issue = ""
        deadline_warning = ""
        deadline_source = "Assignment file"
        final_deadline = text_deadline
        text_parsed = parse_date_string(text_deadline) if text_deadline else None
        csv_parsed = parse_date_string(csv_deadline) if csv_deadline else None

        # Normalize valid dates cleanly
        norm_text_deadline = text_parsed.isoformat() if text_parsed else text_deadline
        norm_csv_deadline = csv_parsed.isoformat() if csv_parsed else csv_deadline

        if len(distinct_csv_dates) > 1:
            # Ambiguous tracker rows with conflicting dates
            alt_desc = ", ".join(f"{d} ({s})" for d, s in distinct_csv_dates)
            final_deadline = "Needs confirmation"
            deadline_issue = "ambiguous_tracker"
            deadline_source = "Ambiguous tracker sources"
            deadline_warning = (
                f"Multiple conflicting tracker deadlines found for {name}: {alt_desc}. "
                "Please choose the correct date or enter one manually."
            )
        elif not text_deadline:
            # Scenario B (missing field), C (empty field), D (alternative found), F (no tracker)
            if csv_deadline:
                final_deadline = norm_csv_deadline
                deadline_issue = "missing_recovered"
                deadline_source = f"Suggested from {csv_source_file}"
                missing_kind = "empty" if text_deadline_present else "missing"
                deadline_warning = (
                    f"Due Date is {missing_kind} in {file_path.name}. "
                    f"Alternative found in {csv_source_file}: {norm_csv_deadline}. "
                    "Please confirm before executing."
                )
            else:
                final_deadline = "Unconfirmed"
                deadline_issue = "missing"
                deadline_source = "Awaiting user confirmation"
                missing_kind = "empty" if text_deadline_present else "missing"
                tracker_note = (
                    "No deadline tracker CSV was found."
                    if not tracker_sources
                    else f"No matching deadline found in {', '.join(tracker_sources)}."
                )
                deadline_warning = (
                    f"Due Date field is {missing_kind} in {file_path.name}. {tracker_note}"
                )
        elif text_parsed is None:
            # Unparseable date string in assignment file
            final_deadline = "Needs confirmation"
            deadline_issue = "invalid_date"
            deadline_source = "Invalid date in assignment file"
            deadline_warning = (
                f"Could not parse due date '{text_deadline}' in {file_path.name}. "
                "Please enter a valid date (YYYY-MM-DD) or leave unconfirmed."
            )
        elif csv_deadline and not _dates_equal(text_deadline, csv_deadline):
            # Scenario E: Conflicting deadlines
            final_deadline = "Needs confirmation"
            deadline_issue = "conflict"
            deadline_source = "Conflict detected"
            deadline_warning = (
                f"Conflicting deadlines: {file_path.name} says {norm_text_deadline}, "
                f"while {csv_source_file} says {norm_csv_deadline}."
            )
        else:
            # Scenario A: Normal deadline (matches tracker or no tracker conflict)
            final_deadline = norm_text_deadline
            deadline_source = (
                f"Assignment file & {csv_source_file}"
                if csv_deadline
                else "Assignment file"
            )

        # Status handling
        status_warning = ""
        status_issue = ""
        if not text_status:
            if csv_status:
                final_status = csv_status
                status_issue = "recovered"
                status_warning = (
                    f"Status missing from {file_path.name}. Recovered from {csv_source_file}: {csv_status}."
                )
            else:
                final_status = "Unknown"
                status_issue = "missing"
                status_warning = f"Status field is missing or empty in {file_path.name}."
        elif csv_status and text_status.lower() != csv_status.lower():
            final_status = "Needs confirmation"
            status_issue = "conflict"
            status_warning = (
                f"Status conflict: {file_path.name} says '{text_status}', "
                f"while {csv_source_file} says '{csv_status}'."
            )
        else:
            final_status = text_status

        deadline_confirmed = not bool(deadline_issue)
        deadline_unresolved = False

        # Re-apply persisted user decision if present (survives restarts!)
        saved = confirmed_decisions.get(key) or confirmed_decisions.get(rel_path)
        if saved:
            saved_due = str(saved.get("due_date", "")).strip()
            saved_source = str(saved.get("source", "User confirmed")).strip()
            saved_status = str(saved.get("status", "")).strip()
            if saved_due:
                final_deadline = saved_due
                deadline_source = saved_source
                deadline_confirmed = True
                deadline_unresolved = bool(saved.get("unresolved", saved_due == "Unconfirmed"))
            if saved_status:
                final_status = saved_status
                status_warning = ""

        assignments.append({
            "key": key,
            "file": file_path.name,
            "relative_path": rel_path,
            "folder": file_path.parent.name,
            "name": name,
            "status": final_status,
            "due_date": final_deadline,
            "task": task,
            "text_deadline": norm_text_deadline or (
                "(empty)" if text_deadline_present else "Missing"
            ),
            "text_deadline_raw": text_deadline,
            "csv_deadline": norm_csv_deadline or "Not available",
            "csv_source_file": csv_source_file or "None",
            "csv_candidates": [
                {"date": d, "source": s} for d, s in distinct_csv_dates
            ],
            "text_status": text_status or "Missing",
            "csv_status": csv_status or "Not available",
            "deadline_issue": deadline_issue,
            "deadline_warning": deadline_warning,
            "deadline_confirmed": deadline_confirmed,
            "deadline_unresolved": deadline_unresolved,
            "deadline_source": deadline_source,
            "status_issue": status_issue,
            "status_warning": status_warning,
            "confirmed_at": saved.get("confirmed_at") if saved else None,
        })

    return assignments
