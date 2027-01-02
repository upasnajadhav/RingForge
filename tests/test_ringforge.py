"""Comprehensive automated tests for RingForge (unittest — zero extra dependencies)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.audit import filter_audit_entries, load_audit_entries, log_action
from core.backup import create_backup, list_backups, restore_backup
from core.discovery import discover_files, discover_workspace
from core.executor import run_workflow
from core.models import default_flagship_workflow
from core.packaging import (
    export_workflow_package,
    install_workflow_package,
    validate_workflow_package,
)
from core.permissions import build_adaptive_policy, check_permission
from core.planner import extract_assignments, validate_date_input
from core.platform_adapter import (
    LocalPortableAdapter,
    NativeRingsPlatformAdapter,
    get_integration_readiness,
)
from core.report_generator import classify_assignment, generate_report
from core.state_store import StateStore


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_normal_file_discovery(self):
        (self.ws / "Coursework").mkdir()
        (self.ws / "Notes").mkdir()
        (self.ws / "Reports").mkdir()
        (self.ws / "Coursework" / "DSA.txt").write_text(
            "Assignment: DSA\nStatus: In Progress\nDue Date: 2027-01-05\nDescription: Trees.\n",
            encoding="utf-8",
        )
        (self.ws / "Notes" / "weekly_notes.txt").write_text("Lecture notes summary.", encoding="utf-8")
        (self.ws / "Notes" / "deadlines.csv").write_text(
            "Subject,Deadline,Status\nDSA,2027-01-05,In Progress\n", encoding="utf-8"
        )

        paths = discover_files(self.ws)
        self.assertEqual(len(paths), 3)

        result = discover_workspace(self.ws)
        self.assertFalse(result["adapted_layout"])
        self.assertEqual(len(result["assignments"]), 1)
        self.assertEqual(len(result["trackers"]), 1)
        self.assertEqual(len(result["notes"]), 1)

    def test_renamed_folders_and_ambiguity(self):
        (self.ws / "Assignments").mkdir()
        (self.ws / "Academic").mkdir()
        (self.ws / "Weekly Reports").mkdir()
        (self.ws / "Assignments" / "OS.txt").write_text(
            "Assignment: Operating Systems\nStatus: Pending\nDue Date: 2027-01-12\n",
            encoding="utf-8",
        )
        (self.ws / "Academic" / "tracker1.csv").write_text(
            "Subject,Deadline,Status\nOperating Systems,2027-01-12,Pending\n", encoding="utf-8"
        )
        (self.ws / "Academic" / "tracker2.csv").write_text(
            "Subject,Deadline,Status\nOperating Systems,2027-01-15,Pending\n", encoding="utf-8"
        )

        result = discover_workspace(self.ws)
        self.assertTrue(result["adapted_layout"])
        self.assertIn("Assignments", result["folder_mapping"]["assignment_folders"])
        self.assertEqual(result["folder_mapping"]["suggested_output_folder"], "Weekly Reports")
        self.assertEqual(len(result["trackers"]), 2)
        self.assertTrue(any(a["type"] == "multiple_trackers" for a in result["ambiguities"]))


class TestDeadlineValidation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "Assignments").mkdir()
        (self.ws / "Academic").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_deadline_scenarios(self):
        # Scenario A: Normal
        (self.ws / "Assignments" / "a_normal.txt").write_text(
            "Assignment: DSA\nDue Date: 2027-01-05\nStatus: In Progress\n", encoding="utf-8"
        )
        # Scenario B: Missing due date field (no CSV match)
        (self.ws / "Assignments" / "b_missing.txt").write_text(
            "Assignment: Physics\nStatus: Pending\n", encoding="utf-8"
        )
        # Scenario C: Empty due date (no CSV match)
        (self.ws / "Assignments" / "c_empty.txt").write_text(
            "Assignment: Chemistry\nDue Date:\nStatus: Pending\n", encoding="utf-8"
        )
        # Scenario D: Missing due date recovered from tracker
        (self.ws / "Assignments" / "d_recovered.txt").write_text(
            "Assignment: Networks\nStatus: Pending\n", encoding="utf-8"
        )
        # Scenario E: Conflict between file and CSV
        (self.ws / "Assignments" / "e_conflict.txt").write_text(
            "Assignment: DBMS\nDue Date: 2027-01-05\nStatus: In Progress\n", encoding="utf-8"
        )
        (self.ws / "Academic" / "deadlines.csv").write_text(
            "Subject,Deadline,Status\n"
            "DSA,2027-01-05,In Progress\n"
            "Networks,2027-01-14,Pending\n"
            "DBMS,2027-01-07,In Progress\n",
            encoding="utf-8",
        )

        items = {i["name"]: i for i in extract_assignments(self.ws)}

        self.assertEqual(items["DSA"]["due_date"], "2027-01-05")
        self.assertTrue(items["DSA"]["deadline_confirmed"])

        self.assertEqual(items["Physics"]["deadline_issue"], "missing")
        self.assertEqual(items["Physics"]["due_date"], "Unconfirmed")

        self.assertEqual(items["Chemistry"]["deadline_issue"], "missing")
        self.assertEqual(items["Chemistry"]["text_deadline"], "(empty)")

        self.assertEqual(items["Networks"]["deadline_issue"], "missing_recovered")
        self.assertEqual(items["Networks"]["csv_deadline"], "2027-01-14")
        self.assertFalse(items["Networks"]["deadline_confirmed"])

        self.assertEqual(items["DBMS"]["deadline_issue"], "conflict")
        self.assertEqual(items["DBMS"]["text_deadline"], "2027-01-05")
        self.assertEqual(items["DBMS"]["csv_deadline"], "2027-01-07")
        self.assertFalse(items["DBMS"]["deadline_confirmed"])

    def test_missing_deadlines_csv(self):
        (self.ws / "Assignments" / "only_file.txt").write_text(
            "Assignment: Solo\nDue Date: 2027-01-20\nStatus: Pending\n", encoding="utf-8"
        )
        (self.ws / "Assignments" / "no_date.txt").write_text(
            "Assignment: Mystery\nStatus: Pending\n", encoding="utf-8"
        )
        items = {i["name"]: i for i in extract_assignments(self.ws)}
        self.assertEqual(items["Solo"]["due_date"], "2027-01-20")
        self.assertTrue(items["Solo"]["deadline_confirmed"])
        self.assertEqual(items["Mystery"]["due_date"], "Unconfirmed")
        self.assertFalse(items["Mystery"]["deadline_confirmed"])

    def test_user_confirmed_dates_persist(self):
        (self.ws / "Assignments" / "dbms.txt").write_text(
            "Assignment: DBMS\nDue Date: 2027-01-05\nStatus: In Progress\n", encoding="utf-8"
        )
        state_file = self.ws / "state.json"
        store1 = StateStore(state_file)
        items1 = extract_assignments(self.ws)
        key = items1[0]["key"]

        # Scenario G: user enters validated custom date
        ok, norm, _ = validate_date_input("2027-01-18")
        self.assertTrue(ok)
        store1.save_confirmed_deadline(self.ws, key, norm, "User entered custom deadline")

        # Invalid date rejected
        ok_bad, _, _ = validate_date_input("not-a-date")
        self.assertFalse(ok_bad)

        # Simulate app restart with fresh StateStore
        store2 = StateStore(state_file)
        items2 = extract_assignments(self.ws, confirmed_decisions=store2.get_confirmed_deadlines(self.ws))
        self.assertEqual(items2[0]["due_date"], "2027-01-18")
        self.assertTrue(items2[0]["deadline_confirmed"])

        # Scenario H: user explicitly leaves unconfirmed
        store2.save_confirmed_deadline(self.ws, key, "Unconfirmed", "User left unconfirmed", unresolved=True)
        items3 = extract_assignments(self.ws, confirmed_decisions=store2.get_confirmed_deadlines(self.ws))
        self.assertEqual(items3[0]["due_date"], "Unconfirmed")
        self.assertTrue(items3[0]["deadline_unresolved"])


class TestClassificationAndReport(unittest.TestCase):
    def test_overdue_and_completed_classification(self):
        today = date(2026, 12, 28)
        self.assertEqual(
            classify_assignment({"status": "Completed", "due_date": "2026-12-01"}, today),
            "COMPLETED",
        )
        self.assertEqual(
            classify_assignment({"status": "In Progress", "due_date": "2026-12-10"}, today),
            "OVERDUE",
        )
        self.assertEqual(
            classify_assignment({"status": "Pending", "due_date": "2027-01-05"}, today),
            "UPCOMING",
        )
        self.assertEqual(
            classify_assignment({"status": "Pending", "due_date": "Unconfirmed"}, today),
            "UNCONFIRMED",
        )

    def test_pdf_report_generation_with_special_chars(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "Reports" / "weekly_report.pdf"
            assignments = [
                {
                    "name": "C++ & Systems <Lab>",
                    "folder": "Coursework",
                    "relative_path": "Coursework/cpp.txt",
                    "status": "In Progress",
                    "due_date": "2026-12-10",
                    "deadline_source": "Assignment file",
                    "task": "Fix memory leaks & test <edge cases>.",
                },
                {
                    "name": "Math Problem Set",
                    "folder": "Coursework",
                    "relative_path": "Coursework/math.txt",
                    "status": "Completed",
                    "due_date": "2026-12-01",
                    "deadline_source": "Assignment file",
                    "task": "Submitted.",
                },
                {
                    "name": "SE Proposal",
                    "folder": "Assignments",
                    "relative_path": "Assignments/se.txt",
                    "status": "Pending",
                    "due_date": "Unconfirmed",
                    "deadline_source": "User left unconfirmed",
                    "task": "Architecture diagram.",
                },
            ]
            res = generate_report(
                assignments,
                out,
                metadata={"auto_duration_seconds": 0.12, "manual_estimate_seconds": 800},
                today_override=date(2026, 12, 28),
            )
            self.assertTrue(Path(res).exists())
            data = Path(res).read_bytes()
            self.assertTrue(data.startswith(b"%PDF-"))
            self.assertGreater(len(data), 1500)


class TestPermissionsAndBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "Coursework").mkdir()
        (self.ws / "Reports").mkdir()
        (self.ws / "Assignments").mkdir()
        (self.ws / "Weekly Reports").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_permissions_approval_denial_and_traversal(self):
        # Default policy
        ok, _ = check_permission("read", "Coursework/a.txt", self.ws)
        self.assertTrue(ok)
        ok, _ = check_permission("write", "Reports/weekly_report.pdf", self.ws)
        self.assertTrue(ok)
        ok, _ = check_permission("overwrite", "Reports/weekly_report.pdf", self.ws, approved=False)
        self.assertFalse(ok)
        ok, _ = check_permission("overwrite", "Reports/weekly_report.pdf", self.ws, approved=True)
        self.assertTrue(ok)
        ok, _ = check_permission("delete", "Coursework/a.txt", self.ws, approved=True)
        self.assertFalse(ok)
        ok, msg = check_permission("read", "../outside_secret.txt", self.ws)
        self.assertFalse(ok)
        self.assertIn("traversal", msg.lower())
        ok, _ = check_permission("write", "Coursework/hack.pdf", self.ws)
        self.assertFalse(ok)

        # Adaptive policy for renamed folders
        wf = default_flagship_workflow()
        policy = build_adaptive_policy(wf, discovered_read_folders=["Assignments"], output_folder="Weekly Reports")
        ok, _ = check_permission("read", "Assignments/os.txt", self.ws, policy=policy)
        self.assertTrue(ok)
        ok, _ = check_permission("write", "Weekly Reports/weekly_report.pdf", self.ws, policy=policy)
        self.assertTrue(ok)
        ok, _ = check_permission("restore", "Weekly Reports/weekly_report.pdf", self.ws, approved=False, policy=policy)
        self.assertFalse(ok)
        ok, _ = check_permission("restore", "Weekly Reports/weekly_report.pdf", self.ws, approved=True, policy=policy)
        self.assertTrue(ok)

    def test_backup_creation_no_collision_and_restore(self):
        report = self.ws / "Reports" / "weekly_report.pdf"
        report.write_bytes(b"%PDF-1.4 version-1")
        b1 = create_backup(report)
        report.write_bytes(b"%PDF-1.4 version-2")
        b2 = create_backup(report)

        self.assertIsNotNone(b1)
        self.assertIsNotNone(b2)
        self.assertNotEqual(b1, b2)
        self.assertEqual(len(list_backups(report.parent / "Backups")), 2)

        restore_backup(b1, report)
        self.assertEqual(report.read_bytes(), b"%PDF-1.4 version-1")


class TestPackagingAndInstall(unittest.TestCase):
    def test_export_validate_and_install_clean_profile(self):
        wf = default_flagship_workflow()
        zip_bytes, manifest, filename = export_workflow_package(wf)
        self.assertTrue(filename.endswith(".ring.zip"))
        self.assertFalse(manifest["includes_personal_files"])

        val = validate_workflow_package(zip_bytes)
        self.assertTrue(val["valid"])
        self.assertEqual(len(val["errors"]), 0)

        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "fresh_state.json")
            res = install_workflow_package(
                zip_bytes,
                state_store=store,
                approved_permissions={
                    "read": True, "write": True, "overwrite": True, "restore": True, "delete": False,
                },
                custom_output_folder="Weekly Reports",
            )
            self.assertTrue(res["success"])
            self.assertEqual(res["workflow"]["output_folder"], "Weekly Reports")
            self.assertEqual(res["workflow"]["source"], "imported")
            self.assertFalse(res["workflow"]["permissions"]["delete"])

    def test_reject_invalid_packages(self):
        # Not a zip
        self.assertFalse(validate_workflow_package(b"not a zip file")["valid"])

        # Missing manifest.json
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("hello.txt", "hi")
        self.assertFalse(validate_workflow_package(buf.getvalue())["valid"])

        # Zip-slip path traversal attempt
        buf2 = io.BytesIO()
        with zipfile.ZipFile(buf2, "w") as zf:
            zf.writestr("../evil.txt", "pwned")
            zf.writestr("manifest.json", json.dumps({"ring_id": "x"}))
            zf.writestr("workflow_config.json", json.dumps({}))
        res2 = validate_workflow_package(buf2.getvalue())
        self.assertFalse(res2["valid"])
        self.assertTrue(any("Unsafe path" in e for e in res2["errors"]))

        # Tampered checksum
        wf = default_flagship_workflow()
        zip_bytes, _, _ = export_workflow_package(wf)
        tampered = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zin, zipfile.ZipFile(tampered, "w") as zout:
            for item in zin.infolist():
                content = zin.read(item.filename)
                if item.filename == "README.md":
                    content += b"\nTAMPERED!"
                zout.writestr(item, content)
        res3 = validate_workflow_package(tampered.getvalue())
        self.assertFalse(res3["valid"])
        self.assertTrue(any("Checksum mismatch" in e for e in res3["errors"]))


class TestAuditAndEndToEnd(unittest.TestCase):
    def test_audit_persistence_and_filtering(self):
        with tempfile.TemporaryDirectory() as tmp:
            audit_jsonl = Path(tmp) / "audit.jsonl"
            audit_txt = Path(tmp) / "audit.txt"
            log_action("File Discovery", "ws", "SUCCESS", "Found 5 files", "ALLOWED", audit_file=audit_jsonl, legacy_file=audit_txt)
            log_action("Delete", "ws/a.txt", "BLOCKED", "Delete blocked", "DENIED", audit_file=audit_jsonl, legacy_file=audit_txt)

            loaded = load_audit_entries(audit_file=audit_jsonl, legacy_file=audit_txt, include_legacy=False)
            self.assertEqual(len(loaded), 2)
            blocked = filter_audit_entries(loaded, status_filter="BLOCKED")
            self.assertEqual(len(blocked), 1)
            self.assertEqual(blocked[0]["permission_decision"], "DENIED")

    def test_end_to_end_execution_on_renamed_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "student_alt"
            (ws / "Assignments").mkdir(parents=True)
            (ws / "Weekly Reports").mkdir(parents=True)
            (ws / "Assignments" / "DSA.txt").write_text(
                "Assignment: DSA\nStatus: In Progress\nDue Date: 2027-01-05\nDescription: Graphs\n",
                encoding="utf-8",
            )
            store = StateStore(root / "state.json")
            audit_jsonl = root / "audit.jsonl"
            audit_txt = root / "audit.txt"
            wf = default_flagship_workflow()

            # First run succeeds
            r1 = run_workflow(
                ws, wf, state_store=store, overwrite_approved=False,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
                today_override=date(2026, 12, 28),
            )
            self.assertTrue(r1["success"])
            self.assertTrue((ws / "Weekly Reports" / "weekly_report.pdf").exists())

            # Second run without approval is BLOCKED
            r2 = run_workflow(
                ws, wf, state_store=store, overwrite_approved=False,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
                today_override=date(2026, 12, 28),
            )
            self.assertFalse(r2["success"])
            self.assertEqual(r2["status"], "BLOCKED")

            # Third run WITH approval creates backup and succeeds
            r3 = run_workflow(
                ws, wf, state_store=store, overwrite_approved=True,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
                today_override=date(2026, 12, 28),
            )
            self.assertTrue(r3["success"])
            self.assertIsNotNone(r3["backup_path"])

    def test_platform_adapter_honesty(self):
        self.assertEqual(LocalPortableAdapter().get_status()["status"], "CONNECTED")
        self.assertEqual(NativeRingsPlatformAdapter().get_status()["status"], "NOT_CONNECTED")
        with self.assertRaises(NotImplementedError):
            NativeRingsPlatformAdapter().publish_ring(b"", {})
        readiness = get_integration_readiness()
        self.assertFalse(readiness["native"]["implemented"])


class TestFinalAuditRegressions(unittest.TestCase):
    def test_nested_folders_and_backup_csv_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            nested = ws / "Semester4" / "Coursework"
            notes = ws / "Notes"
            nested.mkdir(parents=True)
            notes.mkdir(parents=True)
            (nested / "Algorithms.txt").write_text(
                "Assignment: Algorithms\nStatus: In Progress\n",
                encoding="utf-8",
            )
            # Backup CSV inside Notes/ MUST NOT be used as an active tracker
            (notes / "deadlines_backup.csv").write_text(
                "Subject,Deadline,Status\nAlgorithms,2027-01-22,In Progress\n",
                encoding="utf-8",
            )
            # .bak tracker inside Notes/ MUST NOT be used as an active tracker
            (notes / "deadlines_old.bak").write_text(
                "Subject,Deadline,Status\nAlgorithms,2027-01-25,In Progress\n",
                encoding="utf-8",
            )

            disc = discover_workspace(ws)
            self.assertEqual(len(disc["assignments"]), 1)
            self.assertEqual(len(disc["trackers"]), 0)
            self.assertEqual(len(disc["backup_trackers"]), 2)

            items = extract_assignments(ws)
            self.assertEqual(items[0]["due_date"], "Unconfirmed")
            self.assertEqual(items[0]["deadline_issue"], "missing")

    def test_absolute_external_path_blocked(self):
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            ws = Path(tmp1)
            outside = Path(tmp2) / "secret.txt"
            outside.write_text("top secret", encoding="utf-8")
            allowed, msg = check_permission("read", str(outside), ws)
            self.assertFalse(allowed)
            self.assertIn("traversal", msg.lower())

    def test_install_respects_denied_permissions_and_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf = default_flagship_workflow()
            wf["ring_id"] = "shared-lab-ring"
            wf["name"] = "Shared Lab Ring"
            wf["permissions"]["delete"] = True  # Untrusted package requests delete
            zip_bytes, _, _ = export_workflow_package(wf)

            store1 = StateStore(root / "state.json")
            res = install_workflow_package(
                zip_bytes,
                state_store=store1,
                approved_permissions={
                    "read": True,
                    "write": True,
                    "overwrite": False,  # User denies overwrite
                    "restore": True,
                    "delete": False,     # User denies delete
                },
                custom_output_folder="LabReports",
            )
            self.assertTrue(res["success"])

            # Simulate restart
            store2 = StateStore(root / "state.json")
            installed = store2.get_workflow("shared-lab-ring")
            self.assertIsNotNone(installed)
            self.assertFalse(installed["permissions"]["overwrite"])
            self.assertFalse(installed["permissions"]["delete"])
            self.assertEqual(installed["output_folder"], "LabReports")

    def test_preflight_blocks_unresolved_deadline_and_handles_missing_ws(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "conflict_ws"
            (ws / "Assignments").mkdir(parents=True)
            (ws / "Academic").mkdir(parents=True)
            (ws / "Assignments" / "DBMS.txt").write_text(
                "Assignment: DBMS\nDue Date: 2027-01-05\nStatus: In Progress\n",
                encoding="utf-8",
            )
            (ws / "Academic" / "deadlines.csv").write_text(
                "Subject,Deadline,Status\nDBMS,2027-01-11,In Progress\n",
                encoding="utf-8",
            )
            store = StateStore(root / "state.json")
            audit_jsonl = root / "audit.jsonl"
            audit_txt = root / "audit.txt"
            wf = default_flagship_workflow()

            r_conflict = run_workflow(
                ws, wf, state_store=store,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
                today_override=date(2027, 1, 2),
            )
            self.assertFalse(r_conflict["success"])
            self.assertEqual(r_conflict["status"], "NEEDS_REVIEW")

            # Missing workspace must fail gracefully and record audit log
            r_missing = run_workflow(
                root / "does_not_exist", wf, state_store=store,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
                today_override=date(2027, 1, 2),
            )
            self.assertFalse(r_missing["success"])
            self.assertEqual(r_missing["status"], "FAILED")
            entries = load_audit_entries(audit_file=audit_jsonl, legacy_file=audit_txt, include_legacy=False)
            self.assertTrue(any(e["status"] == "FAILED" for e in entries))


if __name__ == "__main__":
    unittest.main(verbosity=2)
