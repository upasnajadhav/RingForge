"""Atomic JSON persistence for RingForge workflows, deadline confirmations, and run history."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.models import (
    BUILTIN_WORKFLOW_IDS,
    FLAGSHIP_WORKFLOW_ID,
    RESEARCH_WORKFLOW_ID,
    default_flagship_workflow,
    default_research_organizer_workflow,
    now_iso,
)

DEFAULT_STATE_FILE = Path("data") / "state.json"


def _normalize_ws_key(workspace_path: str | Path) -> str:
    try:
        return str(Path(workspace_path).resolve()).lower()
    except OSError:
        return str(workspace_path).strip().lower()


def _empty_state() -> Dict[str, Any]:
    flagship = default_flagship_workflow()
    research = default_research_organizer_workflow()
    return {
        "schema_version": 1,
        "active_workspace": "sample_workspace",
        "active_workflow_id": FLAGSHIP_WORKFLOW_ID,
        "workflows": {
            FLAGSHIP_WORKFLOW_ID: flagship,
            RESEARCH_WORKFLOW_ID: research,
        },
        "confirmed_deadlines": {},
        "execution_history": [],
        "settings": {
            "preferred_output_folder": {},
            "preferred_tracker": {},
        },
    }


class StateStore:
    """Manages persistent application state cleanly on disk."""

    def __init__(self, state_file: Optional[str | Path] = None) -> None:
        self.state_file = Path(state_file) if state_file else DEFAULT_STATE_FILE
        self.state = self._load()

    def _load(self) -> Dict[str, Any]:
        if not self.state_file.exists():
            data = _empty_state()
            self._save_data(data)
            return data
        try:
            raw = json.loads(self.state_file.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return _empty_state()
            base = _empty_state()
            base.update(raw)
            if FLAGSHIP_WORKFLOW_ID not in base.get("workflows", {}):
                base.setdefault("workflows", {})[FLAGSHIP_WORKFLOW_ID] = default_flagship_workflow()
            if RESEARCH_WORKFLOW_ID not in base.get("workflows", {}):
                base.setdefault("workflows", {})[RESEARCH_WORKFLOW_ID] = default_research_organizer_workflow()
            return base
        except (OSError, json.JSONDecodeError):
            return _empty_state()

    def _save_data(self, data: Dict[str, Any]) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2, ensure_ascii=False)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(self.state_file.parent),
            prefix=".state_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            os.replace(tmp_path, self.state_file)
        except OSError:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    def save(self) -> None:
        self._save_data(self.state)

    # ---------- Workspace ----------

    def get_active_workspace(self) -> str:
        return str(self.state.get("active_workspace", "sample_workspace"))

    def set_active_workspace(self, workspace_path: str) -> None:
        self.state["active_workspace"] = str(workspace_path)
        self.save()

    def get_preferred_output_folder(self, workspace_path: str | Path) -> Optional[str]:
        return self.state.get("settings", {}).get("preferred_output_folder", {}).get(
            _normalize_ws_key(workspace_path)
        )

    def set_preferred_output_folder(self, workspace_path: str | Path, folder: str) -> None:
        self.state.setdefault("settings", {}).setdefault("preferred_output_folder", {})[
            _normalize_ws_key(workspace_path)
        ] = folder
        self.save()

    def get_preferred_tracker(self, workspace_path: str | Path) -> Optional[str]:
        return self.state.get("settings", {}).get("preferred_tracker", {}).get(
            _normalize_ws_key(workspace_path)
        )

    def set_preferred_tracker(self, workspace_path: str | Path, tracker_rel: Optional[str]) -> None:
        mapping = self.state.setdefault("settings", {}).setdefault("preferred_tracker", {})
        key = _normalize_ws_key(workspace_path)
        if tracker_rel:
            mapping[key] = tracker_rel
        else:
            mapping.pop(key, None)
        self.save()

    # ---------- Workflows ----------

    def list_workflows(self) -> List[Dict[str, Any]]:
        return list(self.state.get("workflows", {}).values())

    def get_workflow(self, ring_id: str) -> Optional[Dict[str, Any]]:
        return self.state.get("workflows", {}).get(ring_id)

    def get_active_workflow(self) -> Dict[str, Any]:
        active_id = self.state.get("active_workflow_id", FLAGSHIP_WORKFLOW_ID)
        wf = self.get_workflow(active_id)
        if wf:
            return wf
        return default_flagship_workflow()

    def set_active_workflow(self, ring_id: str) -> None:
        if ring_id in self.state.get("workflows", {}):
            self.state["active_workflow_id"] = ring_id
            self.save()

    def save_workflow(self, workflow: Dict[str, Any], set_active: bool = False) -> None:
        ring_id = str(workflow["ring_id"])
        self.state.setdefault("workflows", {})[ring_id] = workflow
        if set_active:
            self.state["active_workflow_id"] = ring_id
        self.save()

    def delete_workflow(self, ring_id: str) -> bool:
        if ring_id in BUILTIN_WORKFLOW_IDS:
            return False
        workflows = self.state.get("workflows", {})
        if ring_id in workflows:
            del workflows[ring_id]
            if self.state.get("active_workflow_id") == ring_id:
                self.state["active_workflow_id"] = FLAGSHIP_WORKFLOW_ID
            self.save()
            return True
        return False

    def record_workflow_run(self, ring_id: str, run_summary: Dict[str, Any]) -> None:
        wf = self.get_workflow(ring_id)
        if wf:
            wf["last_run"] = run_summary.get("timestamp", now_iso())
            wf["run_count"] = int(wf.get("run_count", 0)) + 1
        history = self.state.setdefault("execution_history", [])
        history.insert(0, run_summary)
        self.state["execution_history"] = history[:100]
        self.save()

    def get_execution_history(self) -> List[Dict[str, Any]]:
        return list(self.state.get("execution_history", []))

    # ---------- Confirmed Deadlines ----------

    def get_confirmed_deadlines(self, workspace_path: str | Path) -> Dict[str, Dict[str, Any]]:
        ws_key = _normalize_ws_key(workspace_path)
        return dict(self.state.get("confirmed_deadlines", {}).get(ws_key, {}))

    def save_confirmed_deadline(
        self,
        workspace_path: str | Path,
        assignment_key: str,
        due_date: str,
        source: str,
        unresolved: bool = False,
        status: Optional[str] = None,
        relative_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        ws_key = _normalize_ws_key(workspace_path)
        bucket = self.state.setdefault("confirmed_deadlines", {}).setdefault(ws_key, {})
        record = {
            "due_date": due_date,
            "source": source,
            "unresolved": bool(unresolved),
            "confirmed_at": now_iso(),
        }
        if status:
            record["status"] = status
        elif assignment_key in bucket and bucket[assignment_key].get("status"):
            record["status"] = bucket[assignment_key]["status"]
        bucket[assignment_key] = record
        if relative_path:
            bucket[relative_path] = record
        self.save()
        return record

    def clear_confirmed_deadline(
        self,
        workspace_path: str | Path,
        assignment_key: str,
        relative_path: Optional[str] = None,
    ) -> None:
        ws_key = _normalize_ws_key(workspace_path)
        bucket = self.state.get("confirmed_deadlines", {}).get(ws_key, {})
        bucket.pop(assignment_key, None)
        if relative_path:
            bucket.pop(relative_path, None)
        self.save()
