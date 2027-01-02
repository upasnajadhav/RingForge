"""Adaptive, recursive file discovery and semantic classification for RingForge."""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

TEXT_EXTENSIONS = {".txt", ".md"}
CSV_EXTENSIONS = {".csv"}
BACKUP_TRACKER_EXTENSIONS = {".bak"}
REPORT_EXTENSIONS = {".pdf"}

ASSIGNMENT_DIR_HINTS = {
    "coursework", "assignment", "assignments", "homework", "hw", "lab", "labs",
    "practical", "practicals", "submission", "submissions", "task", "tasks",
    "academic", "academics", "course", "courses", "subject", "subjects", "module",
}
NOTES_DIR_HINTS = {
    "note", "notes", "lecture", "lectures", "summary", "summaries",
    "study", "revision", "docs", "documents", "reading", "academic",
}
REPORT_DIR_HINTS = {
    "report", "reports", "weekly report", "weekly reports", "output",
    "outputs", "export", "exports", "generated", "pdf",
}
BACKUP_DIR_HINTS = {"backup", "backups", "archive", "archives"}

IGNORED_DIR_NAMES = {".git", "__pycache__", ".venv", "venv", ".ringforge_cache"}

ASSIGNMENT_KEY_PATTERNS = ("assignment:", "due date:", "deadline:", "course:", "submission:")
TRACKER_NAME_COLS = {"subject", "assignment", "course", "name", "title", "task", "module"}
TRACKER_DATE_COLS = {"deadline", "due date", "due_date", "due", "date", "target date"}


def _norm_token(text: str) -> str:
    return re.sub(r"[\s_\-]+", " ", str(text).strip().lower())


def _is_in_ignored_dir(rel_parts: Tuple[str, ...]) -> bool:
    return any(part.lower() in IGNORED_DIR_NAMES for part in rel_parts[:-1])


def _is_backup_filename(name: str) -> bool:
    stem_norm = _norm_token(Path(name).stem)
    return bool(re.search(r"(^|\s)(backup|bak|archive|old|prev|copy)(\s|$)", stem_norm))


def _is_in_backup_dir(rel_parts: Tuple[str, ...]) -> bool:
    return any(_norm_token(part) in BACKUP_DIR_HINTS for part in rel_parts[:-1])


def _is_in_report_dir(rel_parts: Tuple[str, ...]) -> bool:
    return any(
        _norm_token(part) in REPORT_DIR_HINTS or "report" in _norm_token(part)
        for part in rel_parts[:-1]
    )


def discover_files(workspace_path: str | Path) -> List[Path]:
    """Return all files recursively inside the workspace (preserves original API)."""
    workspace = Path(workspace_path)
    if not workspace.exists():
        raise FileNotFoundError(f"Workspace folder not found: {workspace}")

    discovered: List[Path] = []
    for file_path in sorted(workspace.rglob("*")):
        if file_path.is_file():
            try:
                rel = file_path.relative_to(workspace)
            except ValueError:
                continue
            if _is_in_ignored_dir(rel.parts):
                continue
            discovered.append(file_path)
    return discovered


def read_file(file_path: str | Path) -> str:
    """Safely read a text file with UTF-8 fallback (preserves original API)."""
    path = Path(file_path)
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def _inspect_csv_headers(file_path: Path) -> Tuple[bool, List[str], int]:
    """Check whether a CSV/BAK file looks like a deadline tracker."""
    try:
        with file_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.reader(fh)
            headers = next(reader, [])
            norm_headers = {_norm_token(h) for h in headers if h.strip()}
            row_count = sum(1 for row in reader if any(cell.strip() for cell in row))
        has_name = bool(norm_headers & TRACKER_NAME_COLS)
        has_date = bool(norm_headers & TRACKER_DATE_COLS)
        return (has_name and has_date), [h.strip() for h in headers], row_count
    except (OSError, csv.Error, UnicodeDecodeError):
        return False, [], 0


def _classify_file(
    file_path: Path,
    workspace: Path,
) -> Dict[str, Any]:
    """Deterministically classify a single file using metadata and content inspection."""
    rel = file_path.relative_to(workspace)
    rel_str = str(rel).replace("\\", "/")
    folder_rel = str(rel.parent).replace("\\", "/") if rel.parent != Path(".") else "(root)"
    top_folder = rel.parts[0] if len(rel.parts) > 1 else "(root)"
    suffix = file_path.suffix.lower()
    size_bytes = file_path.stat().st_size if file_path.exists() else 0
    stem_norm = _norm_token(file_path.stem)
    dir_norms = {_norm_token(p) for p in rel.parts[:-1]}

    category = "other"
    confidence = "low"
    reason = "Unclassified supporting file."
    metadata: Dict[str, Any] = {}

    if _is_in_backup_dir(rel.parts):
        category = "backup"
        confidence = "high"
        reason = "Located inside a backup/archive folder."
    elif suffix in REPORT_EXTENSIONS and (
        _is_in_report_dir(rel.parts) or "report" in stem_norm
    ):
        category = "report"
        confidence = "high"
        reason = "PDF document in a report location or named as a report."
    elif suffix in CSV_EXTENSIONS:
        is_tracker, headers, row_count = _inspect_csv_headers(file_path)
        metadata = {"headers": headers, "row_count": row_count}
        if _is_backup_filename(file_path.name):
            category = "backup_tracker"
            confidence = "high"
            reason = "Backup CSV filename detected — excluded from active deadline tracking."
        elif is_tracker:
            category = "deadline_tracker"
            confidence = "high"
            reason = f"CSV contains tracker columns ({', '.join(headers[:5])})."
        elif "deadline" in stem_norm or "due" in stem_norm or "schedule" in stem_norm:
            category = "deadline_tracker"
            confidence = "medium"
            reason = "Filename suggests a deadline tracker CSV (verify headers)."
        else:
            category = "other"
            confidence = "medium"
            reason = "CSV file without standard deadline tracker columns."
    elif suffix in BACKUP_TRACKER_EXTENSIONS:
        is_tracker, headers, row_count = _inspect_csv_headers(file_path)
        metadata = {"headers": headers, "row_count": row_count, "is_backup_extension": True}
        if is_tracker or "deadline" in stem_norm:
            category = "backup_tracker"
            confidence = "medium"
            reason = "Backup copy (.bak) of a deadline tracker — not used as active source."
    elif suffix in TEXT_EXTENSIONS:
        content = read_file(file_path)
        content_lower = content.lower()
        has_assignment_field = bool(
            re.search(r"^\s*(assignment|subject|course|title)\s*:", content, re.MULTILINE | re.IGNORECASE)
        )
        has_due_field = bool(
            re.search(r"^\s*(due\s*date|deadline|due)\s*:", content, re.MULTILINE | re.IGNORECASE)
        )
        has_status_field = bool(
            re.search(r"^\s*status\s*:", content, re.MULTILINE | re.IGNORECASE)
        )
        matches_assignment_dir = bool(dir_norms & ASSIGNMENT_DIR_HINTS) or any(
            hint in stem_norm for hint in ("assignment", "practical", "lab", "homework", "problem")
        )
        matches_notes_dir = bool(dir_norms & NOTES_DIR_HINTS) or any(
            hint in stem_norm for hint in ("note", "notes", "summary", "lecture", "weekly")
        )

        # Extract quick title hint if present
        title_match = re.search(
            r"^\s*(?:assignment|title)\s*:\s*(.+)$", content, re.MULTILINE | re.IGNORECASE
        )
        if title_match:
            metadata["assignment_title"] = title_match.group(1).strip()

        if has_assignment_field and (has_due_field or has_status_field):
            category = "assignment"
            confidence = "high"
            reason = "Structured assignment metadata detected (Assignment/Due/Status fields)."
        elif has_assignment_field:
            category = "assignment"
            confidence = "medium"
            reason = "Contains an Assignment header field."
        elif matches_notes_dir and not (has_due_field or has_assignment_field):
            category = "notes"
            confidence = "high" if "note" in stem_norm or "note" in " ".join(dir_norms) else "medium"
            reason = "Academic notes detected from folder or filename."
        elif matches_assignment_dir:
            category = "assignment_candidate"
            confidence = "low"
            reason = "Located in coursework/assignment folder but lacks structured metadata."
        elif "note" in content_lower or "summary" in content_lower:
            category = "notes"
            confidence = "low"
            reason = "Text content appears to be informal notes."
    elif suffix in REPORT_EXTENSIONS:
        category = "other"
        confidence = "low"
        reason = "PDF file outside detected report folders."

    return {
        "name": file_path.name,
        "path": str(file_path),
        "relative_path": rel_str,
        "folder": top_folder,
        "folder_rel": folder_rel,
        "extension": suffix or "(none)",
        "size_bytes": size_bytes,
        "category": category,
        "confidence": confidence,
        "reason": reason,
        "metadata": metadata,
    }


def _build_folder_tree(workspace: Path, file_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Build a summarized folder inventory showing detected roles per folder."""
    folders: Dict[str, Dict[str, Any]] = {}
    for rec in file_records:
        folder_rel = rec["folder_rel"]
        entry = folders.setdefault(
            folder_rel,
            {
                "folder": folder_rel,
                "file_count": 0,
                "categories": {},
                "detected_role": "General",
            },
        )
        entry["file_count"] += 1
        cat = rec["category"]
        entry["categories"][cat] = entry["categories"].get(cat, 0) + 1

    # Assign human-readable role per folder
    for entry in folders.values():
        cats = entry["categories"]
        if cats.get("backup", 0) > 0:
            entry["detected_role"] = "Backups"
        elif cats.get("report", 0) > 0 or any(
            h in _norm_token(entry["folder"]) for h in ("report", "output", "export")
        ):
            entry["detected_role"] = "Reports Output"
        elif cats.get("assignment", 0) > 0:
            entry["detected_role"] = "Assignments / Coursework"
        elif cats.get("deadline_tracker", 0) > 0 and cats.get("notes", 0) > 0:
            entry["detected_role"] = "Notes & Deadline Tracker"
        elif cats.get("deadline_tracker", 0) > 0:
            entry["detected_role"] = "Deadline Trackers"
        elif cats.get("notes", 0) > 0:
            entry["detected_role"] = "Academic Notes"
        elif cats.get("backup_tracker", 0) > 0:
            entry["detected_role"] = "Backup Data"

    return sorted(folders.values(), key=lambda x: x["folder"].lower())


def discover_workspace(
    workspace_path: str | Path,
    preferred_output_folder: Optional[str] = None,
) -> Dict[str, Any]:
    """Perform adaptive recursive discovery with categorization and ambiguity warnings."""
    workspace = Path(workspace_path)
    if not workspace.exists():
        raise FileNotFoundError(f"Workspace folder not found: {workspace}")

    all_paths = discover_files(workspace)
    records = [_classify_file(p, workspace) for p in all_paths]

    assignments = [r for r in records if r["category"] == "assignment"]
    assignment_candidates = [r for r in records if r["category"] == "assignment_candidate"]
    trackers = [r for r in records if r["category"] == "deadline_tracker"]
    backup_trackers = [r for r in records if r["category"] == "backup_tracker"]
    notes = [r for r in records if r["category"] == "notes"]
    reports = [r for r in records if r["category"] == "report"]
    backups = [r for r in records if r["category"] == "backup"]

    # Determine adaptive folders (top-level segments inside workspace)
    assignment_folders = sorted({r["folder"] for r in assignments + assignment_candidates if r["folder"] != "(root)"})
    notes_folders = sorted({r["folder"] for r in notes + trackers if r["folder"] != "(root)"})
    report_folders = sorted({r["folder"] for r in reports if r["folder"] != "(root)"})

    # Also detect existing empty/named report folders
    for child in workspace.iterdir():
        if child.is_dir() and child.name.lower() not in IGNORED_DIR_NAMES:
            if _norm_token(child.name) in REPORT_DIR_HINTS or "report" in _norm_token(child.name):
                if child.name not in report_folders:
                    report_folders.append(child.name)
    report_folders = sorted(set(report_folders))

    # Suggested output folder
    if preferred_output_folder and (workspace / preferred_output_folder).exists():
        suggested_output = preferred_output_folder
    elif report_folders:
        suggested_output = report_folders[0]
    else:
        suggested_output = preferred_output_folder or "Reports"

    # Build human-readable warnings & ambiguity flags
    warnings: List[Dict[str, str]] = []
    ambiguities: List[Dict[str, Any]] = []

    if not trackers:
        msg = "No active deadline tracker CSV found. RingForge will extract deadlines directly from assignment files."
        if backup_trackers:
            names = ", ".join(b["name"] for b in backup_trackers)
            msg += f" (Detected backup file(s): {names} — backups are not used automatically.)"
        warnings.append({"level": "info", "title": "No Active CSV Tracker", "message": msg})
    elif len(trackers) > 1:
        names = [t["relative_path"] for t in trackers]
        warnings.append({
            "level": "warning",
            "title": "Multiple Deadline Trackers Detected",
            "message": (
                f"Found {len(trackers)} CSV deadline trackers: {', '.join(names)}. "
                "Please verify which tracker should be treated as authoritative if dates disagree."
            ),
        })
        ambiguities.append({
            "type": "multiple_trackers",
            "title": "Ambiguous Deadline Tracker Source",
            "candidates": names,
            "message": "Multiple CSV deadline trackers exist in the workspace.",
        })

    if len(report_folders) > 1:
        warnings.append({
            "level": "warning",
            "title": "Multiple Report Output Folders",
            "message": (
                f"Detected multiple possible report folders: {', '.join(report_folders)}. "
                f"Defaulting to '{suggested_output}' unless changed in Workflow Configuration."
            ),
        })
        ambiguities.append({
            "type": "multiple_report_folders",
            "title": "Multiple Output Folder Candidates",
            "candidates": report_folders,
            "message": "Choose the preferred report output folder explicitly.",
        })

    # Detect duplicate assignment titles
    seen_titles: Dict[str, List[str]] = {}
    for rec in assignments:
        title = rec.get("metadata", {}).get("assignment_title", "")
        if title:
            key = _norm_token(title)
            seen_titles.setdefault(key, []).append(rec["relative_path"])
    for norm_title, paths in seen_titles.items():
        if len(paths) > 1:
            warnings.append({
                "level": "warning",
                "title": "Duplicate Assignment Source",
                "message": f"Multiple files appear to describe '{norm_title}': {', '.join(paths)}.",
            })
            ambiguities.append({
                "type": "duplicate_assignment",
                "title": f"Duplicate assignment: {norm_title}",
                "candidates": paths,
                "message": "Review both files to ensure no duplicate entry or conflict is missed.",
            })

    if not assignments:
        warnings.append({
            "level": "warning",
            "title": "No Structured Assignments Found",
            "message": (
                "No .txt/.md files with an 'Assignment:' header were discovered. "
                "Check the selected workspace folder."
            ),
        })

    if assignment_candidates:
        names = ", ".join(c["relative_path"] for c in assignment_candidates[:5])
        warnings.append({
            "level": "info",
            "title": "Unstructured Files in Coursework Folder",
            "message": f"Found {len(assignment_candidates)} candidate file(s) without 'Assignment:' headers: {names}.",
        })

    # Detect adapted (non-default) layout
    default_names = {"Coursework", "Notes", "Reports"}
    top_dirs = {
        p.name for p in workspace.iterdir()
        if p.is_dir() and p.name.lower() not in IGNORED_DIR_NAMES
    }
    adapted_layout = bool(top_dirs) and not default_names.issubset(top_dirs)

    return {
        "workspace": str(workspace),
        "total_files": len(records),
        "files": records,
        "assignments": assignments,
        "assignment_candidates": assignment_candidates,
        "trackers": trackers,
        "backup_trackers": backup_trackers,
        "notes": notes,
        "reports": reports,
        "backups": backups,
        "folder_tree": _build_folder_tree(workspace, records),
        "folder_mapping": {
            "assignment_folders": assignment_folders,
            "notes_folders": notes_folders,
            "report_folders": report_folders,
            "suggested_output_folder": suggested_output,
            "readable_folders": sorted(set(assignment_folders + notes_folders)),
        },
        "adapted_layout": adapted_layout,
        "warnings": warnings,
        "ambiguities": ambiguities,
    }
