"""Shared models, constants, and workflow templates for RingForge."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

RING_FORMAT_VERSION = "1.0.0"
APP_NAME = "RingForge"
APP_TAGLINE = "Build Once. Share Forever."
COMPETITION_LABEL = "INCURSION 2027 · Track: Rogue Protocol RP-3"

SUPPORTED_PURPOSES = [
    "Weekly Academic Progress Report",
    "Research Paper Inventory & Organizer",
    "Assignment Deadline Audit",
    "Coursework Status Digest",
    "Custom File Summary Workflow",
]

WORKFLOW_TYPES = {
    "academic_report": "Weekly Academic Progress Report",
    "research_organizer": "Research Paper Organizer",
}

EXPORT_FORMATS = ["pdf", "csv", "both"]

DEFAULT_DEPENDENCIES = [
    "streamlit>=1.69.0",
    "pandas>=3.1.2",
    "reportlab>=5.2.0",
    "altair>=6.4.0",
]

FLAGSHIP_WORKFLOW_ID = "weekly-academic-progress-ring"
RESEARCH_WORKFLOW_ID = "research-paper-organizer-ring"
BUILTIN_WORKFLOW_IDS = {FLAGSHIP_WORKFLOW_ID, RESEARCH_WORKFLOW_ID}

DEFAULT_PERMISSIONS = {
    "read": True,
    "write": True,
    "overwrite": True,       # Requires explicit approval at execution time
    "restore": True,         # Requires explicit confirmation at restore time
    "delete": False,         # Strictly blocked by default
}


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_flagship_workflow() -> Dict[str, Any]:
    """Return the default flagship Weekly Academic Progress Report Ring."""
    return {
        "ring_id": FLAGSHIP_WORKFLOW_ID,
        "name": "Weekly Academic Progress Report Ring",
        "version": "1.0.0",
        "description": (
            "Adaptively discovers assignment files, deadline trackers, and academic notes "
            "across any folder layout, validates missing or conflicting deadlines with user "
            "confirmation, enforces permission boundaries, backs up prior outputs, and "
            "generates a polished weekly PDF progress report."
        ),
        "purpose": "Weekly Academic Progress Report",
        "author": "RingForge Team",
        "source": "built-in",
        "installed": True,
        "installed_at": now_iso(),
        "status": "Active",
        "input_folders": ["Coursework", "Notes", "Assignments", "Academic"],
        "auto_discover_inputs": True,
        "output_folder": "Reports",
        "report_filename": "weekly_report.pdf",
        "permissions": dict(DEFAULT_PERMISSIONS),
        "adaptive_folder_hints": {
            "assignments": [
                "coursework", "assignments", "homework", "labs", "practicals",
                "subjects", "courses", "tasks", "academic", "submissions",
            ],
            "notes": [
                "notes", "academic", "study", "lectures", "summaries", "docs",
            ],
            "reports": [
                "reports", "weekly reports", "output", "exports", "generated",
            ],
        },
        "dependencies": list(DEFAULT_DEPENDENCIES),
        "instructions": (
            "1. Connect any academic workspace folder.\n"
            "2. Run File Discovery to inspect detected assignments, trackers, and notes.\n"
            "3. Review and confirm any missing, recovered, or conflicting deadlines.\n"
            "4. Review permission boundaries and approve overwrite if a report exists.\n"
            "5. Execute the workflow to generate a PDF report with automatic backup.\n"
            "6. Inspect the persistent audit log or restore any prior backup."
        ),
        "format_version": RING_FORMAT_VERSION,
        "workflow_type": "academic_report",
        "export_format": "pdf",
        "last_run": None,
        "run_count": 0,
    }


def default_research_organizer_workflow() -> Dict[str, Any]:
    """Return the built-in Research Paper Organizer Ring."""
    return {
        "ring_id": RESEARCH_WORKFLOW_ID,
        "name": "Research Paper Organizer",
        "version": "1.0.0",
        "description": (
            "Scans a selected research folder for PDF papers and supporting documents "
            "(.txt, .md, .bib, .csv, .json), extracts genuinely available metadata without "
            "fabricating missing fields, classifies subjects conservatively, detects exact "
            "and title-based duplicates safely, and generates a CSV and/or PDF inventory "
            "report without deleting, moving, or overwriting original research files."
        ),
        "purpose": "Research Paper Inventory & Organizer",
        "author": "RingForge Team",
        "source": "built-in",
        "installed": True,
        "installed_at": now_iso(),
        "status": "Active",
        "workflow_type": "research_organizer",
        "export_format": "both",
        "include_supporting_docs": True,
        "input_folders": ["Papers", "References", "Research", "Literature"],
        "auto_discover_inputs": True,
        "output_folder": "Reports",
        "report_filename": "research_inventory.pdf",
        "permissions": dict(DEFAULT_PERMISSIONS),
        "adaptive_folder_hints": {
            "papers": ["papers", "research", "literature", "articles", "pdfs", "references", "reading"],
            "reports": ["reports", "inventory reports", "output", "exports"],
        },
        "dependencies": list(DEFAULT_DEPENDENCIES),
        "instructions": (
            "1. Connect a research folder containing PDFs and/or supporting documents.\n"
            "2. Preview scanned files, extracted metadata, missing-field warnings, and duplicate groups.\n"
            "3. Review permissions (originals are read-only; delete is disabled).\n"
            "4. Choose CSV, PDF, or both inventory formats and execute.\n"
            "5. Approve overwrite if an inventory report already exists (automatic backup is saved first).\n"
            "6. Inspect the persistent audit log or restore any prior inventory backup."
        ),
        "format_version": RING_FORMAT_VERSION,
        "last_run": None,
        "run_count": 0,
    }


def resolve_report_paths(
    workspace_path: str | Path,
    output_folder: str = "Reports",
    report_filename: str = "weekly_report.pdf",
) -> Dict[str, Path]:
    """Compute canonical report and backup paths inside a workspace."""
    workspace = Path(workspace_path)
    safe_output = output_folder.strip().strip("/\\") or "Reports"
    safe_name = Path(report_filename.strip() or "weekly_report.pdf").name
    if not safe_name.lower().endswith((".pdf", ".csv")):
        safe_name = f"{safe_name}.pdf"
    report_dir = workspace / safe_output
    return {
        "workspace": workspace,
        "report_folder": report_dir,
        "report_path": report_dir / safe_name,
        "backup_folder": report_dir / "Backups",
        "report_rel_path": f"{safe_output}/{safe_name}".replace("\\", "/"),
    }


def estimate_manual_time_seconds(file_count: int, assignment_count: int, issue_count: int) -> float:
    """Transparent heuristic estimate for manual report creation effort (in seconds).

    Assumptions:
    - Reading/checking each relevant file: ~30s
    - Extracting and formatting each assignment row: ~120s
    - Cross-checking each deadline issue manually: ~90s
    - Laying out, styling, and exporting a summary PDF + backup: ~360s
    """
    return float(
        360
        + max(0, file_count) * 30
        + max(0, assignment_count) * 120
        + max(0, issue_count) * 90
    )


def format_duration(seconds: float) -> str:
    """Format seconds into a concise human-readable duration."""
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.2f} s"
    minutes = int(seconds // 60)
    rem = int(seconds % 60)
    return f"{minutes}m {rem}s" if rem else f"{minutes}m"
