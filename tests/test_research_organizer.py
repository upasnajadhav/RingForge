"""Regression tests for the Research Paper Organizer workflow in RingForge."""

from __future__ import annotations

import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.audit import load_audit_entries
from core.backup import list_backups, restore_backup
from core.executor import run_workflow
from core.models import (
    FLAGSHIP_WORKFLOW_ID,
    RESEARCH_WORKFLOW_ID,
    default_research_organizer_workflow,
)
from core.packaging import (
    export_workflow_package,
    install_workflow_package,
    validate_workflow_package,
)
from core.research_organizer import (
    create_sample_research_workspace,
    extract_pdf_metadata,
    generate_research_inventory_csv,
    generate_research_inventory_pdf,
    scan_research_folder,
)
from core.state_store import StateStore


def _snapshot_files(folder: Path) -> dict[str, str]:
    snap = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file() and "Reports" not in p.parts:
            snap[str(p.relative_to(folder))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return snap


class TestResearchPaperOrganizer(unittest.TestCase):
    def test_both_builtin_workflows_coexist_and_are_protected(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.json")
            ids = {w["ring_id"] for w in store.list_workflows()}
            self.assertIn(FLAGSHIP_WORKFLOW_ID, ids)
            self.assertIn(RESEARCH_WORKFLOW_ID, ids)
            self.assertEqual(store.get_active_workflow()["ring_id"], FLAGSHIP_WORKFLOW_ID)
            self.assertFalse(store.delete_workflow(FLAGSHIP_WORKFLOW_ID))
            self.assertFalse(store.delete_workflow(RESEARCH_WORKFLOW_ID))

    def test_scan_metadata_honesty_and_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = create_sample_research_workspace(Path(tmp) / "research")
            before = _snapshot_files(ws)

            inv = scan_research_folder(ws)
            after = _snapshot_files(ws)
            self.assertEqual(before, after, "Original research files must never be modified or deleted!")

            by_name = {i["filename"]: i for i in inv["items"]}
            self.assertEqual(inv["counts"]["total"], 7)
            self.assertEqual(inv["counts"]["pdf_count"], 4)
            self.assertEqual(inv["counts"]["supporting_count"], 3)

            # Full embedded PDF metadata extracted
            full_pdf = by_name["efficient_graph_algorithms.pdf"]
            self.assertEqual(full_pdf["title"], "Efficient Graph Algorithms for Sparse Networks")
            self.assertEqual(full_pdf["author"], "A. Sharma, R. Patel")
            self.assertEqual(full_pdf["publication_date"], "2026-04-15")
            self.assertEqual(full_pdf["category"], "Algorithms & Theory")
            self.assertEqual(full_pdf["duplicate_status"], "EXACT_DUPLICATE")

            # Exact copy flagged
            self.assertEqual(by_name["graph_algorithms_copy.pdf"]["duplicate_status"], "EXACT_DUPLICATE")

            # Same title with different content flagged as possible duplicate
            self.assertEqual(by_name["efficient_graph_algorithms_v2.pdf"]["duplicate_status"], "POSSIBLE_DUPLICATE_TITLE")

            # Missing author NOT fabricated
            survey = by_name["zero_trust_survey.pdf"]
            self.assertEqual(survey["author"], "Not available")
            self.assertIn("Missing author metadata", survey["warning_text"])
            self.assertEqual(survey["category"], "Security & Cryptography")

            # BibTeX parsed
            bib = by_name["references.bib"]
            self.assertEqual(bib["publication_date"], "2026")
            self.assertEqual(bib["category"], "Databases & Data Systems")

            # Unstructured markdown: zero fabricated metadata
            draft = by_name["unstructured_draft.md"]
            self.assertEqual(draft["title"], "Not available")
            self.assertEqual(draft["author"], "Not available")
            self.assertEqual(draft["publication_date"], "Not available")
            self.assertEqual(draft["category"], "Uncategorized")

    def test_corrupt_pdf_handled_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "broken.pdf"
            bad.write_bytes(b"NOT A REAL PDF FILE")
            meta, warns = extract_pdf_metadata(bad)
            self.assertEqual(meta["title"], "")
            self.assertTrue(any("valid %PDF- header" in w for w in warns))

    def test_csv_and_pdf_inventory_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = create_sample_research_workspace(Path(tmp) / "research")
            inv = scan_research_folder(ws)

            csv_out = Path(tmp) / "out" / "inventory.csv"
            pdf_out = Path(tmp) / "out" / "inventory.pdf"
            generate_research_inventory_csv(inv, csv_out)
            generate_research_inventory_pdf(inv, pdf_out, metadata={"workflow_name": "Research Paper Organizer"})

            self.assertTrue(csv_out.exists())
            with csv_out.open("r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 7)
            self.assertIn("Metadata Warnings", rows[0])

            self.assertTrue(pdf_out.exists())
            self.assertTrue(pdf_out.read_bytes().startswith(b"%PDF-"))

    def test_end_to_end_dispatch_permissions_backup_restore_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = create_sample_research_workspace(root / "research")
            before = _snapshot_files(ws)

            store = StateStore(root / "state.json")
            audit_jsonl = root / "audit.jsonl"
            audit_txt = root / "audit.txt"
            wf = default_research_organizer_workflow()
            wf["export_format"] = "both"

            # First run creates PDF + CSV
            r1 = run_workflow(
                ws, wf, state_store=store, overwrite_approved=False,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
            )
            self.assertTrue(r1["success"])
            self.assertEqual(len(r1["report_paths"]), 2)
            pdf_path = ws / "Reports" / "research_inventory.pdf"
            csv_path = ws / "Reports" / "research_inventory.csv"
            self.assertTrue(pdf_path.exists())
            self.assertTrue(csv_path.exists())

            # Second run without approval is BLOCKED
            r2 = run_workflow(
                ws, wf, state_store=store, overwrite_approved=False,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
            )
            self.assertFalse(r2["success"])
            self.assertEqual(r2["status"], "BLOCKED")

            # Third run WITH approval backs up BOTH pdf and csv and succeeds
            orig_csv = csv_path.read_bytes()
            r3 = run_workflow(
                ws, wf, state_store=store, overwrite_approved=True,
                audit_file=audit_jsonl, legacy_audit_file=audit_txt,
            )
            self.assertTrue(r3["success"])
            self.assertEqual(len(r3["backup_paths"]), 2)

            backups = list_backups(ws / "Reports" / "Backups")
            csv_backups = [b for b in backups if b["extension"] == ".csv"]
            self.assertEqual(len(csv_backups), 1)
            restore_backup(csv_backups[0]["path"], csv_path)
            self.assertEqual(csv_path.read_bytes(), orig_csv)

            # Originals untouched across every run
            self.assertEqual(before, _snapshot_files(ws))

            # Audit log captures scan, blocked overwrite, approval, backups, generation
            entries = load_audit_entries(audit_file=audit_jsonl, legacy_file=audit_txt, include_legacy=False)
            actions = {e["action"] for e in entries}
            self.assertIn("Research Scan", actions)
            self.assertIn("Overwrite", actions)
            self.assertIn("Overwrite Approval", actions)
            self.assertIn("Backup", actions)
            self.assertIn("Inventory Report Generation", actions)

    def test_portable_packaging_and_import(self):
        wf = default_research_organizer_workflow()
        zip_bytes, manifest, filename = export_workflow_package(wf)
        self.assertTrue(filename.startswith("research-paper-organizer-ring-"))
        self.assertTrue(filename.endswith(".ring.zip"))
        self.assertEqual(manifest["workflow_type"], "research_organizer")
        self.assertEqual(manifest["export_format"], "both")
        self.assertFalse(manifest["includes_personal_files"])

        val = validate_workflow_package(zip_bytes)
        self.assertTrue(val["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "fresh_state.json")
            res = install_workflow_package(
                zip_bytes,
                state_store=store,
                approved_permissions={
                    "read": True, "write": True, "overwrite": False, "restore": True, "delete": False,
                },
                custom_output_folder="Inventory Reports",
            )
            self.assertTrue(res["success"])
            inst = res["workflow"]
            self.assertEqual(inst["workflow_type"], "research_organizer")
            self.assertEqual(inst["output_folder"], "Inventory Reports")
            self.assertFalse(inst["permissions"]["overwrite"])
            self.assertFalse(inst["permissions"]["delete"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
