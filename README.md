# RingForge — Build Once. Share Forever.

**INCURSION 2027 · Track: Rogue Protocol RP-3**

RingForge is a portable, adaptive, and permission-controlled agentic workflow studio. Build a workflow once, package it as a checksummed `.ring.zip` archive (without personal files), share it, install it into another workspace, review its permissions, execute it safely, and inspect a complete persistent audit log.

Its flagship workflow is the **Weekly Academic Progress Report Ring**.

---

## Key Features

- **Complete 8-Stage Lifecycle:** `CREATE → CONFIGURE → PACKAGE → SHARE → INSTALL → APPROVE → EXECUTE → AUDIT`
- **Adaptive File Discovery:** Recursively scans any workspace and classifies assignments, deadline trackers, notes, reports, and backups regardless of folder names (e.g., `Coursework/Notes/Reports` or `Assignments/Academic/Weekly Reports`). Detects multiple trackers, duplicate assignments, and missing CSVs.
- **Complete Deadline Validation (Scenarios A–H):** Handles normal dates, missing due dates, empty due dates, tracker recovery suggestions, conflicting dates, missing `deadlines.csv`, custom validated user dates, and explicit "leave unconfirmed" flags. **All decisions persist across restarts** in `data/state.json`.
- **Professional PDF Reports:** ReportLab-generated weekly academic report with a navy/indigo header banner, KPI cards, completion bar, overdue analysis (completed tasks are never marked overdue; unconfirmed tasks are never falsely classified), warnings section, assignment details, and runtime efficiency comparison.
- **Permission & Security Enforcement:** Workspace-bound path containment (blocks `../` and absolute path traversal), blocked deletes by default, explicit overwrite approval, explicit restore confirmation, and an interactive **Security Self-Test Suite** (safe synthetic path checks — never touches real files).
- **Light/Navy Theme Locking:** `.streamlit/config.toml` locks the light base canvas paired with the deep navy sidebar so every primary, secondary, disabled, download, and form submit button retains crisp contrast regardless of OS dark mode.
- **Collision-Safe Backups & Restore:** Microsecond-timestamped automatic backups before every overwrite or restore.
- **Persistent Audit Log:** Structured JSONL (`data/audit_log.jsonl`) + backward-compatible `reports/audit_log.txt` with search, filters, and CSV/JSONL export.
- **Portable `.ring.zip` Packaging:** Manifest, portable config, dependencies, instructions, and SHA-256 checksums. Zero personal files bundled. Rejects corrupt archives, missing manifests, zip-slip path traversal, and tampered files.

---

## Quick Start (Windows / PowerShell)

1. Open a terminal inside the `RingForge` folder (where `app.py` lives):
   ```powershell
   cd RingForge
   ```
2. Activate your virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
3. Verify/install dependencies (Python 3.15.3 compatible):
   ```powershell
   pip install -r requirements.txt
   ```
4. Launch RingForge:
   ```powershell
   streamlit run app.py
   ```

---

## Running Automated Tests

```powershell
python -m unittest discover -s tests -v
```

Tests run offline using Python's built-in `unittest` module and cover discovery, renamed folders, all deadline scenarios (A–H), persistence across restarts, overdue/completed classification, PDF generation with special characters, permission enforcement, path traversal blocking, collision-safe backups, export/import packaging, invalid package rejection, audit logging, and end-to-end workflow execution.

---

## Project Structure

```text
RingForge/
├── app.py                     # Multi-screen Streamlit entry point
├── core/
│   ├── models.py              # Constants, workflow defaults, efficiency estimator
│   ├── discovery.py           # Adaptive recursive discovery & ambiguity detection
│   ├── planner.py             # Assignment extraction & deadline validation (A–H)
│   ├── state_store.py         # Atomic JSON persistence (workflows, confirmations, runs)
│   ├── permissions.py         # Dynamic RBAC & path traversal protection
│   ├── backup.py              # Collision-safe backups & safe restore
│   ├── audit.py               # Structured JSONL + legacy TXT audit log
│   ├── report_generator.py    # Styled ReportLab PDF generator
│   ├── packaging.py           # Portable .ring.zip export, validation & install
│   ├── executor.py            # End-to-end workflow orchestrator
│   └── platform_adapter.py    # Honest Rings platform integration layer
├── ui/
│   ├── theme.py               # Custom CSS design system
│   ├── components.py          # Reusable KPI cards, badges, headers, buttons
│   ├── context.py             # Shared state & live workspace helpers
│   └── pages/                 # All 10 screens
├── tests/
│   └── test_ringforge.py      # Automated unittest suite
├── sample_workspace/          # Original synthetic workspace (Coursework/Notes/Reports)
├── sample_workspace_alt/      # Alternate synthetic workspace (Assignments/Academic/Weekly Reports)
└── requirements.txt
```

---

## Competition Demo Walkthrough (Synthetic Data Only)

1. **Dashboard** — View KPI metrics, status chart, workflow efficiency, and recent audit activity.
2. **Workflow Builder** — Create or customize a Ring, configure folders and permissions, and preview JSON.
3. **Import & Export** — Export the Ring as a `.ring.zip` package (verify `0 personal files`), then switch to **Import** to validate and install it into `sample_workspace_alt`.
4. **File Discovery** — Switch workspace to `sample_workspace_alt` (`Assignments/`, `Academic/`, `Weekly Reports/`) to see automatic layout adaptation.
5. **Deadline Review** — Confirm the recovered date (Computer Networks), resolve the conflict (DBMS), and leave/enter a date for Software Engineering. Restart the app to confirm decisions persist!
6. **Permissions** — Preview allowed/blocked operations and run the interactive Security Boundary Tester (blocked delete & path traversal `../`).
7. **Execution** — Run the workflow end-to-end, watch progress, measure execution time vs. manual estimate, and download the generated PDF.
8. **Reports & Backups** — Re-run with overwrite approval to create an automatic backup, then preview and safely restore a previous backup.
9. **Audit Log** — Search and filter every allowed, approved, and blocked event; export CSV/JSONL.

---

## Native Rings Platform Integration Status

RingForge separates its **working local runtime** from **official native Rings platform publishing** (`core/platform_adapter.py`):

- **Implemented & Working (`LocalPortableAdapter`):** Full local lifecycle, portable `.ring.zip` format with manifest + SHA-256 checksums, validation, cross-workspace install, permission checks, PDF reports, backups, and persistent audit logs.
- **Not Connected (`NativeRingsPlatformAdapter` — Placeholder):** Official Rings SDK, API endpoints, manifest specification, and starter templates were **not present** in this repository. No fake API calls or endpoints were invented. Once official platform specs are available, only `NativeRingsPlatformAdapter` needs to be implemented.

---

*All sample workspace files included in this repository are completely fictional and synthetic.*
