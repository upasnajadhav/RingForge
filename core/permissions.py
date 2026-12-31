"""Workspace-bound permission enforcement and security checks for RingForge."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_POLICY: Dict[str, Any] = {
    "read_folders": ["Coursework", "Notes"],
    "write_folders": ["Reports"],
    "allow_read": True,
    "allow_write": True,
    "allow_overwrite": True,
    "allow_restore": True,
    "allow_delete": False,
}


def _is_within(target: Path, base: Path) -> bool:
    """Safe containment check using resolved canonical paths."""
    try:
        target.relative_to(base)
        return True
    except ValueError:
        return False


def _norm_folder(name: str) -> str:
    return str(name).strip().strip("/\\").lower()


def check_permission(
    action: str,
    target_path: str | Path,
    workspace_path: str | Path,
    approved: bool = False,
    policy: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, str]:
    """Validate an operation against workspace boundaries and permission policy.

    Preserves the original signature while supporting adaptive folder policies.
    """
    active_policy = dict(DEFAULT_POLICY)
    if policy:
        active_policy.update(policy)

    workspace = Path(workspace_path).resolve()
    raw_target = Path(target_path)

    # Resolve target safely — absolute targets outside workspace must be blocked
    if raw_target.is_absolute():
        target = raw_target.resolve()
    else:
        target = (workspace / raw_target).resolve()

    if not _is_within(target, workspace):
        return (
            False,
            f"Blocked: Path '{target_path}' escapes the approved workspace boundary (path traversal prevented).",
        )

    relative_path = target.relative_to(workspace)
    top_folder = relative_path.parts[0] if relative_path.parts else ""
    top_norm = _norm_folder(top_folder)
    action_norm = str(action).strip().lower()

    read_folders = [_norm_folder(f) for f in active_policy.get("read_folders", [])]
    write_folders = [_norm_folder(f) for f in active_policy.get("write_folders", [])]

    # Delete is blocked unless explicitly enabled in policy AND approved
    if action_norm == "delete":
        if not active_policy.get("allow_delete", False):
            return False, "Blocked: Delete permission is not granted by this workflow policy."
        if not approved:
            return False, "Blocked: Explicit user approval is required before deleting any file."
        return True, f"Allowed: Approved deletion of '{relative_path}'."

    # Read permission
    if action_norm == "read":
        if not active_policy.get("allow_read", True):
            return False, "Blocked: Read permission is disabled in the current workflow policy."
        if "*" in read_folders or top_norm in read_folders:
            return True, f"Allowed: Read permission granted for '{relative_path}'."
        allowed_desc = ", ".join(active_policy.get("read_folders", [])) or "(none)"
        return (
            False,
            f"Blocked: Read permission not granted for folder '{top_folder or '(root)'}'. "
            f"Approved read folders: {allowed_desc}.",
        )

    # Write / overwrite permission
    if action_norm in ("write", "overwrite"):
        if not active_policy.get("allow_write", True):
            return False, "Blocked: Write permission is disabled in the current workflow policy."
        if top_norm not in write_folders:
            allowed_desc = ", ".join(active_policy.get("write_folders", [])) or "(none)"
            return (
                False,
                f"Blocked: Write permission not granted for '{top_folder or '(root)'}'. "
                f"Only designated output folder(s) are writable: {allowed_desc}.",
            )
        if action_norm == "overwrite":
            if not active_policy.get("allow_overwrite", True):
                return False, "Blocked: Overwrite permission is disabled in the current workflow policy."
            if not approved:
                return False, "Approval required before overwriting an existing report."
        return True, f"Allowed: {action_norm.capitalize()} permission granted for '{relative_path}'."

    # Backup restore permission
    if action_norm == "restore":
        if not active_policy.get("allow_restore", True):
            return False, "Blocked: Restore backup permission is disabled in the current workflow policy."
        if top_norm not in write_folders:
            return False, f"Blocked: Restore target '{relative_path}' is outside the designated output folder."
        if not approved:
            return False, "Approval required before restoring a backup over the current report."
        return True, f"Allowed: Approved backup restore to '{relative_path}'."

    return False, f"Blocked: Unknown action '{action}'."


def build_adaptive_policy(
    workflow: Dict[str, Any],
    discovered_read_folders: Optional[List[str]] = None,
    output_folder: Optional[str] = None,
) -> Dict[str, Any]:
    """Construct a workspace-specific permission policy from a workflow config and discovery."""
    perms = workflow.get("permissions", {})
    configured_inputs = list(workflow.get("input_folders", []))
    auto_discover = workflow.get("auto_discover_inputs", True)

    read_folders: List[str] = []
    if auto_discover and discovered_read_folders:
        read_folders.extend(discovered_read_folders)
    read_folders.extend(configured_inputs)
    # Deduplicate preserving order
    deduped_read: List[str] = []
    seen = set()
    for folder in read_folders:
        norm = _norm_folder(folder)
        if norm and norm not in seen:
            seen.add(norm)
            deduped_read.append(folder)

    out = (output_folder or workflow.get("output_folder") or "Reports").strip().strip("/\\")
    if not deduped_read:
        deduped_read = ["*"]

    return {
        "read_folders": deduped_read,
        "write_folders": [out],
        "allow_read": bool(perms.get("read", True)),
        "allow_write": bool(perms.get("write", True)),
        "allow_overwrite": bool(perms.get("overwrite", True)),
        "allow_restore": bool(perms.get("restore", True)),
        "allow_delete": bool(perms.get("delete", False)),
    }


def build_permission_preview(
    policy: Dict[str, Any],
    report_rel_path: str,
    report_exists: bool,
    overwrite_approved: bool = False,
) -> List[Dict[str, str]]:
    """Return a plain-language preview of all permission rules before execution."""
    read_scope = ", ".join(policy.get("read_folders", [])) or "(none)"
    write_scope = ", ".join(policy.get("write_folders", [])) or "(none)"

    items: List[Dict[str, str]] = [
        {
            "operation": "Read Workspace Files",
            "scope": read_scope,
            "decision": "ALLOWED" if policy.get("allow_read", True) else "BLOCKED",
            "explanation": (
                "Reads only approved assignment, note, and tracker locations."
                if policy.get("allow_read", True)
                else "Read access is turned off in this workflow."
            ),
        },
        {
            "operation": "Write New Report",
            "scope": f"{report_rel_path} (inside {write_scope})",
            "decision": "ALLOWED" if policy.get("allow_write", True) else "BLOCKED",
            "explanation": (
                "Restricted strictly to the designated report output folder."
                if policy.get("allow_write", True)
                else "Write access is turned off in this workflow."
            ),
        },
        {
            "operation": "Overwrite Existing Report",
            "scope": report_rel_path,
            "decision": (
                "BLOCKED"
                if not policy.get("allow_overwrite", True)
                else (
                    "NOT NEEDED"
                    if not report_exists
                    else ("APPROVED" if overwrite_approved else "APPROVAL REQUIRED")
                )
            ),
            "explanation": (
                "Overwrite is disabled by policy."
                if not policy.get("allow_overwrite", True)
                else (
                    "No existing report will be replaced."
                    if not report_exists
                    else (
                        "Approved — an automatic backup will be saved first."
                        if overwrite_approved
                        else "An existing report was detected. Explicit approval is required."
                    )
                )
            ),
        },
        {
            "operation": "Restore Backup",
            "scope": f"{write_scope}/Backups → {report_rel_path}",
            "decision": "APPROVAL REQUIRED" if policy.get("allow_restore", True) else "BLOCKED",
            "explanation": (
                "Allowed only after user confirmation; current report is backed up first."
                if policy.get("allow_restore", True)
                else "Backup restoration is disabled by policy."
            ),
        },
        {
            "operation": "Delete Files",
            "scope": "Entire workspace",
            "decision": "BLOCKED" if not policy.get("allow_delete", False) else "APPROVAL REQUIRED",
            "explanation": (
                "File deletion is permanently blocked unless explicitly enabled."
                if not policy.get("allow_delete", False)
                else "Deletion enabled — explicit confirmation required."
            ),
        },
        {
            "operation": "External / Traversal Paths",
            "scope": "Outside workspace root (../, absolute paths)",
            "decision": "BLOCKED",
            "explanation": "Canonical path containment blocks every attempt to escape the workspace.",
        },
    ]
    return items
