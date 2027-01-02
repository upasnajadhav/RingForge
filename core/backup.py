"""Collision-safe timestamped backup and restoration utilities for RingForge."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


def create_backup(
    file_path: str | Path,
    backup_folder: Optional[str | Path] = None,
) -> Optional[Path]:
    """Create a collision-safe timestamped backup before overwriting a file."""
    original = Path(file_path)
    if not original.exists():
        return None

    target_dir = Path(backup_folder) if backup_folder else (original.parent / "Backups")
    target_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    candidate = target_dir / f"{original.stem}_{timestamp}{original.suffix}"

    counter = 1
    while candidate.exists():
        candidate = target_dir / f"{original.stem}_{timestamp}_{counter}{original.suffix}"
        counter += 1

    shutil.copy2(original, candidate)
    return candidate


def restore_backup(backup_path: str | Path, original_path: str | Path) -> bool:
    """Restore a selected backup file over the target report path."""
    backup = Path(backup_path)
    original = Path(original_path)

    if not backup.exists():
        raise FileNotFoundError(f"Backup file not found: {backup}")

    original.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup, original)
    return True


def list_backups(
    backup_folder: str | Path,
    extensions: tuple[str, ...] = (".pdf", ".csv"),
) -> List[Dict[str, Any]]:
    """List available PDF/CSV backups sorted newest first with size and timestamp metadata."""
    folder = Path(backup_folder)
    if not folder.exists():
        return []

    allowed = {e.lower() for e in extensions}
    items: List[Dict[str, Any]] = []
    for file_path in folder.iterdir():
        if not file_path.is_file() or file_path.suffix.lower() not in allowed:
            continue
        stat = file_path.stat()
        items.append({
            "name": file_path.name,
            "path": str(file_path),
            "extension": file_path.suffix.lower(),
            "size_bytes": stat.st_size,
            "size_kb": round(stat.st_size / 1024, 1),
            "mtime": stat.st_mtime,
            "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        })
    items.sort(key=lambda x: (x["mtime"], x["name"]), reverse=True)
    return items
