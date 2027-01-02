# RingForge — Build Once. Share Forever.

**INCURSION 2027 · Track: Rogue Protocol RP-3**

RingForge is a portable, adaptive, and permission-controlled agentic workflow studio designed to help students and developers build workflows once, package them, share them across workspaces, and execute them safely.

Users can create and configure workflows, export them as checksummed `.ring.zip` packages, install them into another workspace, review permissions, execute approved operations, and inspect persistent audit logs.

RingForge currently demonstrates two built-in workflows:

1. **Weekly Academic Progress Report** — Automatically discovers academic files, reviews assignment deadlines, tracks progress, and generates professional PDF reports.
2. **Research Paper Organizer** — Scans research folders, extracts available metadata, categorizes papers, detects duplicates, and generates PDF/CSV inventories.

---

## Key Features

### 1. Portable Workflow Lifecycle

Supports an eight-stage workflow lifecycle:

`CREATE → CONFIGURE → PACKAGE → SHARE → INSTALL → APPROVE → EXECUTE → AUDIT`

- Build and configure reusable workflows.
- Export workflows as portable `.ring.zip` packages.
- Validate package manifests and SHA-256 checksums.
- Install workflows into different workspaces.
- Review permissions before execution.
- Maintain persistent execution history and audit records.

### 2. Weekly Academic Progress Report

- Recursively discovers academic assignments, notes, trackers, reports, and backups.
- Adapts to different folder layouts and workspace structures.
- Detects missing or conflicting deadline information.
- Supports deadline validation and user confirmation.
- Preserves confirmed decisions across application restarts.
- Classifies completed, pending, and overdue assignments.
- Generates professional PDF reports with progress metrics, warnings, assignment details, and efficiency comparisons.

### 3. Research Paper Organizer

- Scans research workspaces for PDF papers and supporting documents.
- Supports PDF, TXT, Markdown, BibTeX, CSV, and JSON files.
- Extracts available metadata, including titles, authors, and dates where supported.
- Categorizes papers using conservative topic-based classification.
- Detects exact duplicates using SHA-256 file hashes.
- Identifies possible duplicate titles separately from exact duplicates.
- Highlights missing metadata instead of inventing information.
- Generates research inventory reports in PDF and CSV formats.
- Keeps original research files read-only during inventory generation.

### 4. Permission and Security Enforcement

- Workspace-bound path containment.
- Blocks path traversal attempts such as `../`.
- Blocks unauthorized deletion operations.
- Requires explicit overwrite approval.
- Supports explicit restore confirmation.
- Includes an interactive Security Self-Test Suite using synthetic test paths.

### 5. Backups and Audit Logging

- Collision-safe, timestamped automatic backups.
- Backup and restore support for generated reports.
- Persistent structured JSONL audit logs.
- Backward-compatible text audit logs.
- Searchable and filterable audit activity.
- CSV and JSONL audit exports.

### 6. Portable Packaging

- Packages workflows with manifests, configuration, instructions, and SHA-256 checksums.
- Validates imported archives.
- Rejects corrupt packages, missing manifests, tampered files, and zip-slip path traversal.
- Keeps personal workspace files out of exported workflow packages.

### 7. User Interface

- Streamlit-based multi-screen interface.
- Dashboard with workflow and execution metrics.
- Workflow builder and configuration.
- Import and export screens.
- Execution monitoring.
- Reports, backups, and audit history.
- Light canvas with a consistent navy sidebar and accessible button styling.

---

## Quick Start (Windows / PowerShell)

### Requirements

- Python 3
- Git
- pip

### Installation

1. Clone the repository:

   ```powershell
   git clone https://github.com/upasnajadhav/RingForge.git
   cd RingForge
   ```

2. Create a virtual environment:

   ```powershell
   python -m venv .venv
   ```

3. Activate it:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Launch RingForge:

   ```powershell
   streamlit run app.py
   ```

The application will open in your browser.

---

## Running Automated Tests

Run the complete test suite:

```powershell
python -m unittest discover -s tests -v
```

The verified test run reported **24 passing tests and zero failures**.

Coverage includes:

- Adaptive file discovery.
- Deadline validation and persistence.
- Assignment status classification.
- PDF report generation.
- Permission enforcement and path traversal protection.
- Backup and restore operations.
- Workflow packaging and import validation.
- Audit logging.
- Research metadata extraction.
- Research categorization.
- Exact and possible duplicate detection.
- Research inventory generation.

---

## Project Structure

```text
RingForge/
├── app.py
├── core/
│   ├── models.py
│   ├── discovery.py
│   ├── planner.py
│   ├── permissions.py
│   ├── backup.py
│   ├── audit.py
│   ├── report_generator.py
│   ├── research_organizer.py
│   ├── state_store.py
│   ├── packaging.py
│   ├── executor.py
│   └── platform_adapter.py
├── ui/
│   ├── theme.py
│   ├── components.py
│   ├── context.py
│   └── pages/
├── tests/
│   ├── test_ringforge.py
│   └── test_research_organizer.py
├── sample_workspace/
├── sample_workspace_alt/
├── sample_research_workspace/
│   ├── Papers/
│   └── References/
├── requirements.txt
└── README.md
```

---

## Competition Demo Walkthrough

All demonstrations use fictional, synthetic sample data.

### Workflow 1: Weekly Academic Progress Report

1. **Dashboard:** Explore workflow metrics and recent activity.
2. **Workflow Builder:** Configure the academic progress workflow.
3. **Import & Export:** Package and validate a `.ring.zip` archive.
4. **Workspace Adaptation:** Switch to an alternate workspace with a different folder structure.
5. **Deadline Review:** Resolve missing or conflicting deadline information.
6. **Permissions:** Inspect allowed and blocked operations and run the security self-test.
7. **Execution:** Execute the workflow and generate a PDF report.
8. **Reports & Backups:** Review generated reports and demonstrate backup and restore.
9. **Audit Log:** Inspect and export recorded execution events.

### Workflow 2: Research Paper Organizer

1. Select the `sample_research_workspace`.
2. Launch the Research Paper Organizer.
3. Scan the research folder and its supporting documents.
4. Review extracted metadata and topic categorization.
5. Inspect exact duplicate and possible duplicate-title groups.
6. Generate the research inventory in PDF and CSV formats.
7. Review the generated reports and execution history.
8. Verify that original research files remain unchanged.

---

## Native Rings Platform Integration Status

RingForge distinguishes between its working local runtime and official native Rings platform integration.

**Implemented and working — LocalPortableAdapter**

- Local workflow lifecycle.
- Portable `.ring.zip` packaging.
- Manifest and SHA-256 validation.
- Cross-workspace installation.
- Permission-controlled execution.
- Report generation, backups, and persistent audit logging.

**Not connected — NativeRingsPlatformAdapter**

The official Rings SDK, API endpoints, manifest specification, and starter templates were not available in the project environment. Native platform publishing has therefore not been claimed or simulated.

The adapter is an integration placeholder intended for implementation when the official platform specifications are available.

---

## Team STARKSTORM

Built for **INCURSION 2027 — Rogue Protocol RP-3**.

**Repository:** https://github.com/upasnajadhav/RingForge

All included sample workspace data is fictional and synthetic.