"""Portable ZIP workflow packaging, validation, export, and import for RingForge."""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Dict, List, Optional, Tuple, Union

from core.models import DEFAULT_DEPENDENCIES, RING_FORMAT_VERSION, now_iso

MAX_ARCHIVE_FILES = 50
MAX_UNCOMPRESSED_BYTES = 10 * 1024 * 1024  # 10 MB safety cap

REQUIRED_ARCHIVE_FILES = {"manifest.json", "workflow_config.json"}
REQUIRED_MANIFEST_FIELDS = {"ring_id", "name", "version", "format_version", "permissions"}

DISALLOWED_PERSONAL_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv", ".bak"}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")
    return slug or "custom-ring"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _build_portable_config(workflow: Dict[str, Any]) -> Dict[str, Any]:
    """Strip any personal absolute paths before packaging a workflow."""
    return {
        "ring_id": workflow.get("ring_id") or _slugify(workflow.get("name", "ring")),
        "name": workflow.get("name", "Untitled Ring"),
        "version": workflow.get("version", "1.0.0"),
        "description": workflow.get("description", ""),
        "purpose": workflow.get("purpose", "Weekly Academic Progress Report"),
        "workflow_type": workflow.get("workflow_type", "academic_report"),
        "export_format": workflow.get("export_format", "pdf"),
        "include_supporting_docs": bool(workflow.get("include_supporting_docs", True)),
        "author": workflow.get("author", "RingForge User"),
        "input_folders": list(workflow.get("input_folders", ["Coursework", "Notes"])),
        "auto_discover_inputs": bool(workflow.get("auto_discover_inputs", True)),
        "output_folder": workflow.get("output_folder", "Reports"),
        "report_filename": workflow.get("report_filename", "weekly_report.pdf"),
        "permissions": dict(workflow.get("permissions", {
            "read": True,
            "write": True,
            "overwrite": True,
            "restore": True,
            "delete": False,
        })),
        "adaptive_folder_hints": dict(workflow.get("adaptive_folder_hints", {})),
        "dependencies": list(workflow.get("dependencies", DEFAULT_DEPENDENCIES)),
        "instructions": workflow.get("instructions", ""),
    }


def _build_instructions_md(config: Dict[str, Any]) -> str:
    perms = config["permissions"]
    perm_lines = [
        f"- **Read workspace files:** {'Requested' if perms.get('read') else 'Not requested'}",
        f"- **Write reports:** {'Requested' if perms.get('write') else 'Not requested'}",
        f"- **Overwrite reports:** {'Approval required' if perms.get('overwrite') else 'Not requested'}",
        f"- **Restore backups:** {'Approval required' if perms.get('restore') else 'Not requested'}",
        f"- **Delete files:** {'REQUESTED (review carefully!)' if perms.get('delete') else 'NOT requested (blocked)'}",
    ]
    return (
        f"# {config['name']} (v{config['version']})\n\n"
        f"**Purpose:** {config['purpose']}\n\n"
        f"## Description\n\n{config['description']}\n\n"
        f"## Requested Permissions\n\n" + "\n".join(perm_lines) + "\n\n"
        f"## Usage Instructions\n\n{config['instructions'] or 'Connect a workspace, review permissions, and execute.'}\n\n"
        f"## Privacy Guarantee\n\n"
        f"This portable Ring package contains **configuration and metadata only**. "
        f"No personal student files, assignment contents, or generated reports are included.\n"
    )


def export_workflow_package(
    workflow: Dict[str, Any],
) -> Tuple[bytes, Dict[str, Any], str]:
    """Package a workflow into a portable, checksummed ZIP archive (no personal files).

    Returns:
        (zip_bytes, manifest_dict, suggested_filename)
    """
    config = _build_portable_config(workflow)
    ring_id = config["ring_id"]
    version = config["version"]

    files_payload: Dict[str, bytes] = {
        "workflow_config.json": json.dumps(config, indent=2, ensure_ascii=False).encode("utf-8"),
        "requirements.txt": ("\n".join(config["dependencies"]) + "\n").encode("utf-8"),
        "INSTRUCTIONS.md": _build_instructions_md(config).encode("utf-8"),
        "README.md": (
            f"# {config['name']}\n\n"
            f"Portable RingForge workflow package (format v{RING_FORMAT_VERSION}).\n"
            f"Built once. Ready to import into any RingForge workspace.\n"
        ).encode("utf-8"),
    }

    checksums = {name: _sha256_bytes(data) for name, data in sorted(files_payload.items())}
    files_payload["checksums.json"] = json.dumps(checksums, indent=2).encode("utf-8")

    manifest: Dict[str, Any] = {
        "format_version": RING_FORMAT_VERSION,
        "package_type": "ringforge-portable-workflow",
        "ring_id": ring_id,
        "name": config["name"],
        "version": version,
        "description": config["description"],
        "purpose": config["purpose"],
        "workflow_type": config["workflow_type"],
        "export_format": config["export_format"],
        "author": config["author"],
        "created_at": now_iso(),
        "entrypoint": "core.executor:run_workflow",
        "includes_personal_files": False,
        "permissions": config["permissions"],
        "dependencies": config["dependencies"],
        "folder_hints": {
            "input_folders": config["input_folders"],
            "output_folder": config["output_folder"],
            "auto_discover_inputs": config["auto_discover_inputs"],
        },
        "files": sorted(list(files_payload.keys()) + ["manifest.json"]),
        "checksums": checksums,
        "native_rings_compatibility": {
            "status": "local-portable-format",
            "note": (
                "Uses RingForge portable ZIP format v1.0. Native platform upload requires "
                "official Rings platform SDK/manifest specifications."
            ),
        },
    }
    files_payload["manifest.json"] = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in sorted(files_payload.items()):
            zf.writestr(name, data)

    safe_filename = f"{_slugify(ring_id)}-v{re.sub(r'[^0-9A-Za-z._-]', '', version)}.ring.zip"
    return buffer.getvalue(), manifest, safe_filename


def _is_unsafe_zip_member(member_name: str) -> bool:
    """Detect zip-slip path traversal or absolute paths."""
    if not member_name or "\x00" in member_name:
        return True
    normalized = member_name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        return True
    parts = PurePosixPath(normalized).parts
    if ".." in parts:
        return True
    return False


def validate_workflow_package(
    zip_source: Union[bytes, str, Path, BinaryIO],
) -> Dict[str, Any]:
    """Validate a portable workflow ZIP package before installation.

    Returns a dict with:
        valid (bool), errors (list), warnings (list), manifest (dict|None), config (dict|None), members (list)
    """
    errors: List[str] = []
    warnings: List[str] = []
    members: List[str] = []
    manifest: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None

    try:
        if isinstance(zip_source, (bytes, bytearray)):
            stream: Any = io.BytesIO(zip_source)
        elif isinstance(zip_source, (str, Path)):
            stream = Path(zip_source)
        else:
            raw = zip_source.read()
            stream = io.BytesIO(raw)

        with zipfile.ZipFile(stream, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ARCHIVE_FILES:
                errors.append(f"Package contains too many files ({len(infos)} > {MAX_ARCHIVE_FILES}).")
                return {
                    "valid": False, "errors": errors, "warnings": warnings,
                    "manifest": None, "config": None, "members": [],
                }

            total_size = 0
            for info in infos:
                if _is_unsafe_zip_member(info.filename):
                    errors.append(f"Unsafe path detected in archive: '{info.filename}'.")
                    continue
                total_size += info.file_size
                if total_size > MAX_UNCOMPRESSED_BYTES:
                    errors.append("Package exceeds the 10 MB uncompressed safety limit.")
                    break
                if not info.is_dir():
                    members.append(info.filename)

            if errors:
                return {
                    "valid": False, "errors": errors, "warnings": warnings,
                    "manifest": None, "config": None, "members": members,
                }

            member_set = set(members)
            missing = REQUIRED_ARCHIVE_FILES - member_set
            if missing:
                errors.append(f"Missing required package file(s): {', '.join(sorted(missing))}.")
                return {
                    "valid": False, "errors": errors, "warnings": warnings,
                    "manifest": None, "config": None, "members": members,
                }

            # Check for accidental personal data files
            for name in members:
                ext = Path(name).suffix.lower()
                if ext in DISALLOWED_PERSONAL_EXTENSIONS:
                    warnings.append(
                        f"Unexpected data file '{name}' detected inside package. "
                        "Portable Rings should not bundle personal academic files."
                    )

            # Parse manifest.json
            try:
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                if not isinstance(manifest, dict):
                    errors.append("manifest.json must be a JSON object.")
                    manifest = None
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                errors.append(f"Invalid manifest.json: {exc}")

            # Parse workflow_config.json
            try:
                config = json.loads(zf.read("workflow_config.json").decode("utf-8"))
                if not isinstance(config, dict):
                    errors.append("workflow_config.json must be a JSON object.")
                    config = None
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                errors.append(f"Invalid workflow_config.json: {exc}")

            if manifest:
                missing_fields = [f for f in REQUIRED_MANIFEST_FIELDS if not manifest.get(f)]
                if missing_fields:
                    errors.append(
                        f"manifest.json is missing required field(s): {', '.join(missing_fields)}."
                    )
                if not isinstance(manifest.get("permissions"), dict):
                    errors.append("manifest.json 'permissions' must be a JSON object.")
                elif manifest["permissions"].get("delete"):
                    warnings.append(
                        "SECURITY WARNING: This package requests DELETE permission. Review carefully before approving."
                    )
                if manifest.get("format_version") and str(manifest["format_version"]).split(".")[0] != RING_FORMAT_VERSION.split(".")[0]:
                    warnings.append(
                        f"Package format version ({manifest['format_version']}) differs from current RingForge ({RING_FORMAT_VERSION})."
                    )

            # Verify SHA-256 checksums if present
            if "checksums.json" in member_set:
                try:
                    checksums = json.loads(zf.read("checksums.json").decode("utf-8"))
                    if isinstance(checksums, dict):
                        for fname, expected in checksums.items():
                            if fname not in member_set:
                                errors.append(f"Checksum lists missing file: '{fname}'.")
                                continue
                            actual = _sha256_bytes(zf.read(fname))
                            if actual != expected:
                                errors.append(f"Checksum mismatch for '{fname}' (file may be tampered or corrupted).")
                except (UnicodeDecodeError, json.JSONDecodeError):
                    warnings.append("Could not parse checksums.json; integrity verification skipped.")
            else:
                warnings.append("Package does not include checksums.json for integrity verification.")

    except zipfile.BadZipFile:
        errors.append("The uploaded file is not a valid ZIP archive.")
    except OSError as exc:
        errors.append(f"Could not read package file: {exc}")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "manifest": manifest,
        "config": config,
        "members": sorted(members),
    }


def install_workflow_package(
    zip_source: Union[bytes, str, Path, BinaryIO],
    state_store,
    approved_permissions: Dict[str, bool],
    custom_output_folder: Optional[str] = None,
    adapted_input_folders: Optional[List[str]] = None,
    set_active: bool = True,
) -> Dict[str, Any]:
    """Validate and install a portable workflow package into the application state."""
    validation = validate_workflow_package(zip_source)
    if not validation["valid"]:
        return {
            "success": False,
            "errors": validation["errors"],
            "warnings": validation["warnings"],
            "workflow": None,
        }

    manifest = validation["manifest"]
    config = validation["config"]

    requested_perms = dict(config.get("permissions", {}))
    # Never silently grant a permission the user didn't approve
    effective_perms = {
        perm: bool(requested_perms.get(perm, False) and approved_permissions.get(perm, False))
        for perm in ("read", "write", "overwrite", "restore", "delete")
    }

    input_folders = adapted_input_folders if adapted_input_folders is not None else list(config.get("input_folders", ["Coursework", "Notes"]))
    output_folder = (custom_output_folder or config.get("output_folder") or "Reports").strip().strip("/\\")

    installed_workflow: Dict[str, Any] = {
        "ring_id": config.get("ring_id") or manifest["ring_id"],
        "name": config.get("name") or manifest["name"],
        "version": config.get("version") or manifest["version"],
        "description": config.get("description") or manifest.get("description", ""),
        "purpose": config.get("purpose") or manifest.get("purpose", "Weekly Academic Progress Report"),
        "workflow_type": config.get("workflow_type") or manifest.get("workflow_type", "academic_report"),
        "export_format": config.get("export_format") or manifest.get("export_format", "pdf"),
        "include_supporting_docs": bool(config.get("include_supporting_docs", True)),
        "author": config.get("author") or manifest.get("author", "External"),
        "source": "imported",
        "installed": True,
        "installed_at": now_iso(),
        "status": "Active",
        "input_folders": input_folders,
        "auto_discover_inputs": bool(config.get("auto_discover_inputs", True)),
        "output_folder": output_folder,
        "report_filename": config.get("report_filename", "weekly_report.pdf"),
        "permissions": effective_perms,
        "adaptive_folder_hints": dict(config.get("adaptive_folder_hints", {})),
        "dependencies": list(config.get("dependencies", DEFAULT_DEPENDENCIES)),
        "instructions": config.get("instructions", ""),
        "format_version": manifest.get("format_version", RING_FORMAT_VERSION),
        "last_run": None,
        "run_count": 0,
    }

    state_store.save_workflow(installed_workflow, set_active=set_active)
    return {
        "success": True,
        "errors": [],
        "warnings": validation["warnings"],
        "workflow": installed_workflow,
        "manifest": manifest,
    }
