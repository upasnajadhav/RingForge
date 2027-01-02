"""End-to-end RingForge workflow orchestrator with safety checks and progress tracking."""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.audit import log_action
from core.backup import create_backup
from core.discovery import discover_workspace
from core.models import estimate_manual_time_seconds, now_iso, resolve_report_paths
from core.permissions import build_adaptive_policy, check_permission
from core.planner import extract_assignments
from core.report_generator import classify_assignment, generate_report
from core.research_organizer import (
    generate_research_inventory_csv,
    generate_research_inventory_pdf,
    scan_research_folder,
)

ProgressCallback = Callable[[int, int, str, str, str], None]


def run_workflow(
    workspace_path: str | Path,
    workflow: Dict[str, Any],
    state_store=None,
    overwrite_approved: bool = False,
    output_folder_override: Optional[str] = None,
    preferred_tracker: Optional[str] = None,
    confirmed_decisions: Optional[Dict[str, Dict[str, Any]]] = None,
    progress_callback: Optional[ProgressCallback] = None,
    audit_file: Optional[Path] = None,
    legacy_audit_file: Optional[Path] = None,
    today_override: Optional[date] = None,
) -> Dict[str, Any]:
    """Execute the full workflow safely end-to-end without crashing on exceptions."""
    if workflow.get("workflow_type") == "research_organizer":
        return run_research_organizer_workflow(
            workspace_path=workspace_path,
            workflow=workflow,
            state_store=state_store,
            overwrite_approved=overwrite_approved,
            output_folder_override=output_folder_override,
            progress_callback=progress_callback,
            audit_file=audit_file,
            legacy_audit_file=legacy_audit_file,
        )

    started = time.perf_counter()
    wf_name = workflow.get("name", "Weekly Academic Progress Report Ring")
    ring_id = workflow.get("ring_id", "unknown-ring")
    total_steps = 6
    steps_log: List[Dict[str, str]] = []

    def emit(idx: int, title: str, status: str, detail: str) -> None:
        steps_log.append({"step": title, "status": status, "detail": detail})
        if progress_callback:
            progress_callback(idx, total_steps, title, status, detail)

    def _audit(action: str, target: str, status: str, msg: str, decision: Optional[str] = None) -> None:
        log_action(
            action, target, status, msg,
            permission_decision=decision,
            workflow_name=wf_name,
            audit_file=audit_file,
            legacy_file=legacy_audit_file,
        )

    workspace = Path(workspace_path)
    out_folder = output_folder_override or workflow.get("output_folder") or "Reports"
    report_filename = workflow.get("report_filename") or "weekly_report.pdf"

    result: Dict[str, Any] = {
        "success": False,
        "status": "FAILED",
        "error": None,
        "steps": steps_log,
        "report_path": None,
        "backup_path": None,
        "discovery": None,
        "assignments": [],
        "counts": {},
        "duration_seconds": 0.0,
        "manual_estimate_seconds": 0.0,
        "timestamp": now_iso(),
    }

    try:
        # Step 1: Discover workspace
        discovery = discover_workspace(workspace, preferred_output_folder=out_folder)
        result["discovery"] = discovery
        if not output_folder_override and discovery["folder_mapping"]["suggested_output_folder"]:
            out_folder = discovery["folder_mapping"]["suggested_output_folder"]
        emit(
            1, "Discover Workspace Files", "DONE",
            f"Found {discovery['total_files']} files ({len(discovery['assignments'])} assignments, "
            f"{len(discovery['trackers'])} tracker(s))."
        )
        _audit(
            "File Discovery", str(workspace), "SUCCESS",
            f"Discovered {discovery['total_files']} files and {len(discovery['assignments'])} assignment file(s).",
            decision="ALLOWED",
        )

        # Step 2: Extract assignments & validate deadlines
        decisions = confirmed_decisions
        if decisions is None and state_store is not None:
            decisions = state_store.get_confirmed_deadlines(workspace)
        assignments = extract_assignments(
            workspace,
            confirmed_decisions=decisions,
            preferred_tracker=preferred_tracker,
        )
        result["assignments"] = assignments

        pending_deadlines = [
            a for a in assignments if a.get("deadline_issue") and not a.get("deadline_confirmed")
        ]
        if pending_deadlines:
            msg = (
                f"{len(pending_deadlines)} assignment(s) have unconfirmed missing or conflicting deadlines. "
                "Please review them on the Deadline Review page before executing."
            )
            emit(2, "Validate Deadlines", "BLOCKED", msg)
            result["status"] = "NEEDS_REVIEW"
            result["error"] = msg
            _audit("Deadline Validation", str(workspace), "BLOCKED", msg, decision="DENIED")
            return result

        emit(
            2, "Validate Deadlines", "DONE",
            f"Validated {len(assignments)} assignment(s); no unresolved review prompts."
        )

        # Step 3: Check permissions
        paths = resolve_report_paths(workspace, out_folder, report_filename)
        report_path = paths["report_path"]
        report_rel = paths["report_rel_path"]
        policy = build_adaptive_policy(
            workflow,
            discovered_read_folders=discovery["folder_mapping"]["readable_folders"],
            output_folder=out_folder,
        )

        report_exists = report_path.exists()
        action = "overwrite" if report_exists else "write"
        allowed, perm_msg = check_permission(
            action=action,
            target_path=report_rel,
            workspace_path=workspace,
            approved=overwrite_approved,
            policy=policy,
        )

        if not allowed:
            emit(3, "Check Permissions", "BLOCKED", perm_msg)
            result["status"] = "BLOCKED"
            result["error"] = perm_msg
            _audit(
                "Overwrite" if report_exists else "Write Permission",
                str(report_path),
                "BLOCKED",
                perm_msg,
                decision="DENIED",
            )
            return result

        if report_exists and overwrite_approved:
            _audit(
                "Overwrite Approval", str(report_path), "APPROVED",
                "User explicitly approved overwriting the existing report with automatic backup.",
                decision="APPROVED",
            )

        emit(3, "Check Permissions", "DONE", perm_msg)

        # Step 4: Automatic backup before overwrite
        backup_path = None
        if report_exists:
            backup_path = create_backup(report_path, backup_folder=paths["backup_folder"])
            if backup_path:
                result["backup_path"] = str(backup_path)
                emit(4, "Backup Existing Report", "DONE", f"Saved backup: {backup_path.name}")
                _audit(
                    "Backup", str(backup_path), "SUCCESS",
                    f"Automatic backup created before overwriting {report_path.name}.",
                    decision="ALLOWED",
                )
            else:
                emit(4, "Backup Existing Report", "SKIPPED", "No existing file needed backup.")
        else:
            emit(4, "Backup Existing Report", "SKIPPED", "No previous report exists yet.")

        # Step 5: Generate PDF report
        today = today_override or date.today()
        counts = {
            "total": len(assignments),
            "completed": sum(1 for a in assignments if classify_assignment(a, today) == "COMPLETED"),
            "upcoming": sum(1 for a in assignments if classify_assignment(a, today) == "UPCOMING"),
            "overdue": sum(1 for a in assignments if classify_assignment(a, today) == "OVERDUE"),
            "unconfirmed": sum(1 for a in assignments if classify_assignment(a, today) == "UNCONFIRMED"),
        }
        result["counts"] = counts

        issue_count = sum(1 for a in assignments if a.get("deadline_issue"))
        manual_est = estimate_manual_time_seconds(discovery["total_files"], len(assignments), issue_count)
        elapsed_so_far = time.perf_counter() - started

        generate_report(
            assignments,
            report_path,
            metadata={
                "workflow_name": wf_name,
                "workspace_name": workspace.name or str(workspace),
                "auto_duration_seconds": elapsed_so_far,
                "manual_estimate_seconds": manual_est,
            },
            today_override=today,
        )
        duration = time.perf_counter() - started
        result["duration_seconds"] = round(duration, 4)
        result["manual_estimate_seconds"] = manual_est
        result["report_path"] = str(report_path)

        emit(5, "Generate PDF Report", "DONE", f"Created {report_path.name} ({report_path.stat().st_size:,} bytes).")
        _audit(
            "Report Generation", str(report_path), "SUCCESS",
            f"Generated weekly PDF report ({counts['total']} total, {counts['overdue']} overdue, {counts['unconfirmed']} unconfirmed).",
            decision="ALLOWED",
        )

        # Step 6: Persist execution history
        run_summary = {
            "timestamp": result["timestamp"],
            "ring_id": ring_id,
            "workflow_name": wf_name,
            "workspace": str(workspace),
            "report_path": str(report_path),
            "backup_path": str(backup_path) if backup_path else None,
            "status": "SUCCESS",
            "counts": counts,
            "duration_seconds": result["duration_seconds"],
            "manual_estimate_seconds": manual_est,
        }
        if state_store is not None:
            state_store.record_workflow_run(ring_id, run_summary)

        emit(6, "Record Execution Audit", "DONE", "Execution logged to persistent audit trail.")
        result["success"] = True
        result["status"] = "SUCCESS"
        return result

    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        result["error"] = err_msg
        result["status"] = "FAILED"
        result["duration_seconds"] = round(time.perf_counter() - started, 4)
        emit(6, "Execution Error", "FAILED", err_msg)
        _audit("Report Generation", str(workspace / out_folder), "FAILED", err_msg, decision="N/A")
        return result


def run_research_organizer_workflow(
    workspace_path: str | Path,
    workflow: Dict[str, Any],
    state_store=None,
    overwrite_approved: bool = False,
    output_folder_override: Optional[str] = None,
    export_format_override: Optional[str] = None,
    progress_callback: Optional[ProgressCallback] = None,
    audit_file: Optional[Path] = None,
    legacy_audit_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute the Research Paper Organizer Ring safely without altering originals."""
    started = time.perf_counter()
    wf_name = workflow.get("name", "Research Paper Organizer")
    ring_id = workflow.get("ring_id", "research-paper-organizer-ring")
    total_steps = 6
    steps_log: List[Dict[str, str]] = []

    def emit(idx: int, title: str, status: str, detail: str) -> None:
        steps_log.append({"step": title, "status": status, "detail": detail})
        if progress_callback:
            progress_callback(idx, total_steps, title, status, detail)

    def _audit(action: str, target: str, status: str, msg: str, decision: Optional[str] = None) -> None:
        log_action(
            action, target, status, msg,
            permission_decision=decision,
            workflow_name=wf_name,
            audit_file=audit_file,
            legacy_file=legacy_audit_file,
        )

    workspace = Path(workspace_path)
    out_folder = (output_folder_override or workflow.get("output_folder") or "Reports").strip().strip("/\\") or "Reports"
    raw_stem = Path(workflow.get("report_filename") or "research_inventory.pdf").stem
    export_fmt = (export_format_override or workflow.get("export_format") or "both").lower()
    if export_fmt not in ("pdf", "csv", "both"):
        export_fmt = "both"
    include_supporting = bool(workflow.get("include_supporting_docs", True))

    target_paths: List[Path] = []
    if export_fmt in ("pdf", "both"):
        target_paths.append(workspace / out_folder / f"{raw_stem}.pdf")
    if export_fmt in ("csv", "both"):
        target_paths.append(workspace / out_folder / f"{raw_stem}.csv")

    result: Dict[str, Any] = {
        "success": False,
        "status": "FAILED",
        "workflow_type": "research_organizer",
        "export_format": export_fmt,
        "error": None,
        "steps": steps_log,
        "report_path": None,
        "report_paths": [],
        "backup_path": None,
        "backup_paths": [],
        "inventory": None,
        "counts": {},
        "duration_seconds": 0.0,
        "manual_estimate_seconds": 0.0,
        "timestamp": now_iso(),
    }

    try:
        # Step 1: Scan research folder (read-only)
        inventory = scan_research_folder(
            workspace,
            include_supporting=include_supporting,
            output_folder=out_folder,
        )
        result["inventory"] = inventory
        counts = inventory["counts"]
        result["counts"] = counts
        emit(
            1, "Scan Research Folder (Read-Only)", "DONE",
            f"Found {counts['total']} file(s): {counts['pdf_count']} PDF(s), "
            f"{counts['supporting_count']} supporting doc(s)."
        )
        _audit(
            "Research Scan", str(workspace), "SUCCESS",
            f"Scanned {counts['total']} research files ({counts['pdf_count']} PDFs, {counts['supporting_count']} supporting). Originals untouched.",
            decision="ALLOWED",
        )

        # Step 2: Metadata extraction & duplicate summary
        emit(
            2, "Extract Metadata & Detect Duplicates", "DONE",
            f"{counts['missing_metadata']} file(s) missing metadata fields; "
            f"{counts['duplicate_groups']} duplicate group(s) flagged."
        )

        # Step 3: Permission checks (write/overwrite restricted to output folder)
        policy = build_adaptive_policy(
            workflow,
            discovered_read_folders=inventory["readable_folders"] or ["*"],
            output_folder=out_folder,
        )
        existing_targets = [p for p in target_paths if p.exists()]
        for target_path in target_paths:
            rel_target = f"{out_folder}/{target_path.name}"
            action = "overwrite" if target_path.exists() else "write"
            allowed, perm_msg = check_permission(
                action=action,
                target_path=rel_target,
                workspace_path=workspace,
                approved=overwrite_approved,
                policy=policy,
            )
            if not allowed:
                emit(3, "Check Permissions", "BLOCKED", perm_msg)
                result["status"] = "BLOCKED"
                result["error"] = perm_msg
                _audit(
                    "Overwrite" if target_path.exists() else "Write Permission",
                    str(target_path),
                    "BLOCKED",
                    perm_msg,
                    decision="DENIED",
                )
                return result

        if existing_targets and overwrite_approved:
            _audit(
                "Overwrite Approval",
                ", ".join(str(p) for p in existing_targets),
                "APPROVED",
                "User explicitly approved overwriting existing research inventory report(s) with backup.",
                decision="APPROVED",
            )
        emit(3, "Check Permissions", "DONE", f"Approved write target inside '{out_folder}/' (delete blocked).")

        # Step 4: Collision-safe backup before overwrite
        backup_dir = workspace / out_folder / "Backups"
        backup_paths: List[str] = []
        for existing in existing_targets:
            bk = create_backup(existing, backup_folder=backup_dir)
            if bk:
                backup_paths.append(str(bk))
                _audit(
                    "Backup", str(bk), "SUCCESS",
                    f"Automatic backup created before overwriting {existing.name}.",
                    decision="ALLOWED",
                )
        result["backup_paths"] = backup_paths
        result["backup_path"] = backup_paths[0] if backup_paths else None
        if backup_paths:
            emit(4, "Backup Existing Inventory", "DONE", f"Saved {len(backup_paths)} backup file(s).")
        else:
            emit(4, "Backup Existing Inventory", "SKIPPED", "No previous inventory file needed backup.")

        # Step 5: Generate CSV and/or PDF inventory reports
        generated: List[str] = []
        for target_path in target_paths:
            if target_path.suffix.lower() == ".csv":
                generated.append(generate_research_inventory_csv(inventory, target_path))
            else:
                generated.append(
                    generate_research_inventory_pdf(
                        inventory,
                        target_path,
                        metadata={
                            "workflow_name": wf_name,
                            "workspace_name": workspace.name or str(workspace),
                        },
                    )
                )
            _audit(
                "Inventory Report Generation",
                str(target_path),
                "SUCCESS",
                f"Generated {target_path.name} ({counts['total']} items, {counts['duplicate_groups']} duplicate group(s)).",
                decision="ALLOWED",
            )

        duration = time.perf_counter() - started
        manual_est = float(240 + counts["total"] * 150 + counts["duplicate_groups"] * 120)
        result["report_paths"] = generated
        result["report_path"] = generated[0] if generated else None
        result["duration_seconds"] = round(duration, 4)
        result["manual_estimate_seconds"] = manual_est
        emit(5, "Generate Inventory Report(s)", "DONE", f"Created: {', '.join(Path(p).name for p in generated)}.")

        # Step 6: Persist execution history
        run_summary = {
            "timestamp": result["timestamp"],
            "ring_id": ring_id,
            "workflow_name": wf_name,
            "workflow_type": "research_organizer",
            "workspace": str(workspace),
            "report_path": result["report_path"],
            "report_paths": generated,
            "backup_path": result["backup_path"],
            "status": "SUCCESS",
            "counts": counts,
            "duration_seconds": result["duration_seconds"],
            "manual_estimate_seconds": manual_est,
        }
        if state_store is not None:
            state_store.record_workflow_run(ring_id, run_summary)

        emit(6, "Record Execution Audit", "DONE", "Inventory run recorded to persistent audit trail.")
        result["success"] = True
        result["status"] = "SUCCESS"
        return result

    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        result["error"] = err_msg
        result["status"] = "FAILED"
        result["duration_seconds"] = round(time.perf_counter() - started, 4)
        emit(6, "Execution Error", "FAILED", err_msg)
        _audit("Inventory Report Generation", str(workspace / out_folder), "FAILED", err_msg, decision="N/A")
        return result
