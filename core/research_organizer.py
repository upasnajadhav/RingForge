"""Research Paper Organizer core module for RingForge.

Scans research folders for PDF and supporting documents, extracts ONLY genuinely
available metadata (never fabricates missing titles, authors, or dates), detects
duplicates safely via SHA-256 and normalized title matching, and generates CSV/PDF
inventory reports. Never modifies, moves, or deletes original research files.

Uses Python standard library + ReportLab only (zero extra dependencies).
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zlib
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Supported research document extensions
PDF_EXTENSIONS = {".pdf"}
SUPPORTING_TEXT_EXTENSIONS = {".txt", ".md"}
BIB_EXTENSIONS = {".bib"}
DATA_EXTENSIONS = {".csv", ".json"}
ALL_RESEARCH_EXTENSIONS = PDF_EXTENSIONS | SUPPORTING_TEXT_EXTENSIONS | BIB_EXTENSIONS | DATA_EXTENSIONS

IGNORED_DIR_NAMES = {".git", "__pycache__", ".venv", "venv", ".ringforge_cache"}
BACKUP_DIR_NAMES = {"backups", "backup", "archive", "archives"}
OUTPUT_DIR_NAMES = {"reports", "weekly reports", "inventory reports", "output", "outputs", "exports"}

# Conservative keyword rules ONLY used as secondary fallback when explicit metadata lacks category
CATEGORY_KEYWORDS: List[Tuple[str, Tuple[str, ...]]] = [
    ("Machine Learning & AI", ("machine learning", "neural network", "transformer", "deep learning", "nlp", "llm", "reinforcement learning")),
    ("Systems & Networking", ("operating system", "distributed system", "network", "routing", "consensus", "kernel", "cloud")),
    ("Security & Cryptography", ("security", "cryptography", "encryption", "zero trust", "threat", "authentication", "privacy")),
    ("Databases & Data Systems", ("database", "sql", "indexing", "transaction", "query optimization", "warehouse")),
    ("Algorithms & Theory", ("algorithm", "complexity", "graph theory", "optimization", "np-hard", "automata")),
    ("Software Engineering", ("software engineering", "testing", "architecture", "devops", "agile", "refactoring")),
    ("Human-Computer Interaction", ("usability", "accessibility", "hci", "interface", "user study")),
]

# Palette consistent with RingForge PDF theme
NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#1E293B")
INDIGO = colors.HexColor("#4F46E5")
INDIGO_LIGHT = colors.HexColor("#EEF2FF")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
SURFACE = colors.HexColor("#F8FAFC")
WHITE = colors.white
GREEN = colors.HexColor("#059669")
GREEN_BG = colors.HexColor("#ECFDF5")
BLUE = colors.HexColor("#2563EB")
BLUE_BG = colors.HexColor("#EFF6FF")
RED = colors.HexColor("#DC2626")
RED_BG = colors.HexColor("#FEF2F2")
AMBER = colors.HexColor("#D97706")
AMBER_BG = colors.HexColor("#FFFBEB")


def _esc(val: Any) -> str:
    return escape(str(val if val is not None else ""))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(title).lower())


def _decode_pdf_string(raw: bytes) -> str:
    """Decode a PDF literal string or hex string without fabricating text."""
    raw = raw.strip()
    if not raw:
        return ""
    if raw.startswith(b"<") and raw.endswith(b">"):
        hex_body = re.sub(rb"\s+", b"", raw[1:-1])
        if len(hex_body) % 2 == 1:
            hex_body += b"0"
        try:
            decoded = bytes.fromhex(hex_body.decode("ascii"))
            if decoded.startswith(b"\xfe\xff"):
                return decoded[2:].decode("utf-16-be", errors="ignore").strip()
            if decoded.startswith(b"\xff\xfe"):
                return decoded[2:].decode("utf-16-le", errors="ignore").strip()
            return decoded.decode("latin-1", errors="ignore").strip()
        except (ValueError, UnicodeDecodeError):
            return ""
    if raw.startswith(b"(") and raw.endswith(b")"):
        inner = raw[1:-1]
        # Handle basic PDF backslash escapes
        inner = (
            inner.replace(rb"\(", b"(")
            .replace(rb"\)", b")")
            .replace(rb"\\", b"\\")
            .replace(rb"\n", b"\n")
            .replace(rb"\r", b" ")
            .replace(rb"\t", b" ")
        )
        if inner.startswith(b"\xfe\xff"):
            return inner[2:].decode("utf-16-be", errors="ignore").strip()
        try:
            return inner.decode("utf-8").strip()
        except UnicodeDecodeError:
            return inner.decode("latin-1", errors="ignore").strip()
    return ""


def _parse_pdf_date(raw: str) -> str:
    """Parse PDF Info date D:YYYYMMDDHHmmSS... into ISO YYYY-MM-DD if valid."""
    text = str(raw or "").strip()
    match = re.search(r"D:(\d{4})(\d{2})?(\d{2})?", text)
    if not match:
        iso_match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
        if iso_match:
            return iso_match.group(0)
        year_match = re.fullmatch(r"\d{4}", text)
        return text if year_match else ""
    year = match.group(1)
    month = match.group(2)
    day = match.group(3)
    if year and month and day:
        try:
            return date(int(year), int(month), int(day)).isoformat()
        except ValueError:
            return year
    if year and month:
        return f"{year}-{month}"
    return year


def _clean_pdf_placeholder(value: str) -> str:
    """Discard default ReportLab/PDF generator placeholder strings."""
    cleaned = str(value or "").strip()
    if cleaned.lower() in {"", "anonymous", "untitled", "(anonymous)", "(unspecified)", "unspecified", "none", "unknown"}:
        return ""
    return cleaned


def _extract_xmp_metadata(data: bytes) -> Dict[str, str]:
    """Extract Dublin Core fields from an embedded XMP XML packet if present."""
    out: Dict[str, str] = {}
    start = data.find(b"<x:xmpmeta")
    end = data.find(b"</x:xmpmeta>")
    if start == -1 or end == -1 or end <= start:
        return out
    snippet = data[start : end + len(b"</x:xmpmeta>")]
    try:
        root = ET.fromstring(snippet)
    except ET.ParseError:
        return out

    def _first_text(local_name: str) -> str:
        for elem in root.iter():
            tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
            if tag == local_name:
                if elem.text and elem.text.strip():
                    return elem.text.strip()
                li_texts = [
                    child.text.strip()
                    for child in elem.iter()
                    if child.tag.endswith("li") and child.text and child.text.strip()
                ]
                if li_texts:
                    return ", ".join(li_texts)
        return ""

    title = _clean_pdf_placeholder(_first_text("title"))
    author = _clean_pdf_placeholder(_first_text("creator"))
    subject = _clean_pdf_placeholder(_first_text("subject") or _first_text("description"))
    pub_date = _parse_pdf_date(_first_text("CreateDate") or _first_text("date"))
    if title:
        out["title"] = title
    if author:
        out["author"] = author
    if subject:
        out["subject"] = subject
    if pub_date:
        out["publication_date"] = pub_date
    return out


def extract_pdf_metadata(file_path: Path) -> Tuple[Dict[str, str], List[str]]:
    """Extract real PDF Info / XMP metadata using stdlib only.

    Never invents missing titles, authors, or dates. Gracefully reports warnings
    if the PDF is unreadable, encrypted, or has compressed object streams.
    """
    meta = {
        "title": "",
        "author": "",
        "publication_date": "",
        "subject": "",
        "keywords": "",
        "metadata_source": "None",
    }
    warnings: List[str] = []

    try:
        data = file_path.read_bytes()
    except OSError as exc:
        return meta, [f"Could not read file: {exc}"]

    if not data.startswith(b"%PDF-"):
        return meta, ["File does not have a valid %PDF- header."]

    if b"/Encrypt" in data:
        warnings.append("PDF appears encrypted; metadata extraction skipped.")
        return meta, warnings

    # Inspect Info dictionary entries (uncompressed raw bytes + any FlateDecode streams as fallback)
    def _scan_info_dict(blob: bytes) -> Dict[str, str]:
        found: Dict[str, str] = {}
        # Match /Title (...), /Title <...>, etc. (supports escaped parens)
        for key, out_key in (
            (b"Title", "title"),
            (b"Author", "author"),
            (b"Subject", "subject"),
            (b"Keywords", "keywords"),
            (b"CreationDate", "raw_date"),
        ):
            pat_lit = rb"/" + key + rb"\s*\((?:\\.|[^\\)])*\)"
            pat_hex = rb"/" + key + rb"\s*<[0-9A-Fa-f\s]*>"
            m = re.search(pat_lit, blob) or re.search(pat_hex, blob)
            if m:
                raw_val = m.group(0)[len(key) + 1 :].strip()
                val = _decode_pdf_string(raw_val)
                if out_key == "raw_date":
                    parsed = _parse_pdf_date(val)
                    if parsed:
                        found["publication_date"] = parsed
                else:
                    cleaned = _clean_pdf_placeholder(val)
                    if cleaned:
                        found[out_key] = cleaned
        return found

    extracted = _scan_info_dict(data)
    sources: List[str] = []
    if extracted:
        sources.append("PDF Info")

    # Also check embedded XMP packet
    xmp = _extract_xmp_metadata(data)
    if xmp:
        for k, v in xmp.items():
            if not extracted.get(k) and v:
                extracted[k] = v
        sources.append("XMP")

    # Optional: check decompressed FlateDecode object streams only if Info dict lacked fields
    if not (extracted.get("title") and extracted.get("author")):
        for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.DOTALL):
            chunk = m.group(1)
            if len(chunk) > 200_000:
                continue
            try:
                decompressed = zlib.decompress(chunk)
            except zlib.error:
                continue
            if any(tok in decompressed for tok in (b"/Title", b"/Author", b"/Subject")):
                extra = _scan_info_dict(decompressed)
                if extra:
                    for k, v in extra.items():
                        if not extracted.get(k) and v:
                            extracted[k] = v
                    if "PDF Info (stream)" not in sources:
                        sources.append("PDF Info (stream)")

    for k in ("title", "author", "publication_date", "subject", "keywords"):
        if extracted.get(k):
            meta[k] = extracted[k]

    meta["metadata_source"] = " + ".join(sources) if sources else "None"
    return meta, warnings


def extract_text_doc_metadata(file_path: Path) -> Tuple[Dict[str, str], List[str]]:
    """Extract explicit key-value metadata from .txt/.md supporting documents."""
    meta = {
        "title": "",
        "author": "",
        "publication_date": "",
        "subject": "",
        "keywords": "",
        "metadata_source": "None",
    }
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return meta, [f"Could not read file: {exc}"]

    details: Dict[str, str] = {}
    for line in content.splitlines()[:40]:
        cleaned = re.sub(r"^[-*#>\s]+", "", line.strip()).replace("**", "")
        if ":" in cleaned:
            key, val = cleaned.split(":", 1)
            nk = key.strip().lower()
            if nk and nk not in details and val.strip():
                details[nk] = val.strip()

    field_map = {
        "title": ("title", "paper", "paper title", "document title"),
        "author": ("author", "authors", "creator"),
        "publication_date": ("publication date", "published", "date", "year"),
        "subject": ("subject", "category", "topic", "domain"),
        "keywords": ("keywords", "tags"),
    }
    found_any = False
    for target_key, aliases in field_map.items():
        for alias in aliases:
            if details.get(alias):
                meta[target_key] = details[alias]
                found_any = True
                break

    if found_any:
        meta["metadata_source"] = "Document headers"
    return meta, []


def extract_bib_metadata(file_path: Path) -> Tuple[Dict[str, str], List[str]]:
    """Extract available fields from the first BibTeX entry (or summarize count)."""
    meta = {
        "title": "",
        "author": "",
        "publication_date": "",
        "subject": "",
        "keywords": "",
        "metadata_source": "None",
    }
    warnings: List[str] = []
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return meta, [f"Could not read file: {exc}"]

    entries = re.findall(r"@\w+\s*\{", content)
    if len(entries) > 1:
        warnings.append(f"BibTeX contains {len(entries)} entries; showing fields from first entry.")

    for field, out_key in (
        ("title", "title"),
        ("author", "author"),
        ("year", "publication_date"),
        ("keywords", "keywords"),
        ("subject", "subject"),
    ):
        m = re.search(rf"\b{field}\s*=\s*(?:\{{([^}}]+)\}}|\"([^\"]+)\"|(\d{{4}}))", content, re.IGNORECASE)
        if m:
            val = next((g for g in m.groups() if g is not None), "").strip()
            if val:
                meta[out_key] = val

    if any(meta[k] for k in ("title", "author", "publication_date", "keywords", "subject")):
        meta["metadata_source"] = "BibTeX"
    return meta, warnings


def _classify_category(
    filename: str,
    folder_name: str,
    meta: Dict[str, str],
) -> Tuple[str, str]:
    """Determine subject/category conservatively from metadata, then folder/keyword hints."""
    if meta.get("subject"):
        return meta["subject"], "metadata"

    haystack = " ".join([
        meta.get("keywords", ""),
        meta.get("title", ""),
        filename,
        folder_name if folder_name != "(root)" else "",
    ]).lower()

    for category_name, keywords in CATEGORY_KEYWORDS:
        if any(kw in haystack for kw in keywords):
            return category_name, "keyword_hint"

    return "Uncategorized", "none"


def _is_skipped_dir(rel_parts: Tuple[str, ...]) -> bool:
    for part in rel_parts[:-1]:
        low = part.lower()
        if low in IGNORED_DIR_NAMES or low in BACKUP_DIR_NAMES or low in OUTPUT_DIR_NAMES:
            return True
    return False


def scan_research_folder(
    workspace_path: str | Path,
    include_supporting: bool = True,
    output_folder: Optional[str] = None,
) -> Dict[str, Any]:
    """Scan a workspace/research folder without altering any original files."""
    workspace = Path(workspace_path)
    if not workspace.exists():
        raise FileNotFoundError(f"Research folder not found: {workspace}")

    extra_skip = {output_folder.strip().strip("/\\").lower()} if output_folder else set()
    allowed_exts = ALL_RESEARCH_EXTENSIONS if include_supporting else PDF_EXTENSIONS

    records: List[Dict[str, Any]] = []
    skipped_files = 0
    readable_folders: set[str] = set()

    for file_path in sorted(workspace.rglob("*")):
        if not file_path.is_file():
            continue
        try:
            rel = file_path.relative_to(workspace)
        except ValueError:
            continue
        if _is_skipped_dir(rel.parts):
            continue
        if any(p.lower() in extra_skip for p in rel.parts[:-1]):
            continue

        suffix = file_path.suffix.lower()
        if suffix not in allowed_exts:
            skipped_files += 1
            continue

        rel_str = str(rel).replace("\\", "/")
        top_folder = rel.parts[0] if len(rel.parts) > 1 else "(root)"
        if top_folder != "(root)":
            readable_folders.add(top_folder)

        file_warnings: List[str] = []
        if suffix in PDF_EXTENSIONS:
            file_type = "PDF Paper"
            meta, extract_warnings = extract_pdf_metadata(file_path)
            file_warnings.extend(extract_warnings)
        elif suffix in BIB_EXTENSIONS:
            file_type = "BibTeX Reference"
            meta, extract_warnings = extract_bib_metadata(file_path)
            file_warnings.extend(extract_warnings)
        elif suffix in SUPPORTING_TEXT_EXTENSIONS:
            file_type = "Supporting Note"
            meta, extract_warnings = extract_text_doc_metadata(file_path)
            file_warnings.extend(extract_warnings)
        else:
            file_type = "Supporting Data"
            meta = {
                "title": "",
                "author": "",
                "publication_date": "",
                "subject": "",
                "keywords": "",
                "metadata_source": "None",
            }
            file_warnings.append("Tabular/JSON supporting file — paper metadata not applicable.")

        # Explicit missing metadata warnings (only for papers, notes, bib)
        if suffix not in DATA_EXTENSIONS:
            if not meta.get("title"):
                file_warnings.append("Missing title metadata")
            if not meta.get("author"):
                file_warnings.append("Missing author metadata")
            if not meta.get("publication_date"):
                file_warnings.append("Missing publication date")

        category, category_source = _classify_category(file_path.name, rel.parent.name, meta)
        sha256 = _sha256_file(file_path)
        size_bytes = file_path.stat().st_size

        records.append({
            "filename": file_path.name,
            "relative_path": rel_str,
            "folder": top_folder,
            "extension": suffix,
            "file_type": file_type,
            "size_bytes": size_bytes,
            "size_kb": round(size_bytes / 1024, 1),
            "sha256": sha256,
            "title": meta.get("title") or "Not available",
            "title_raw": meta.get("title", ""),
            "author": meta.get("author") or "Not available",
            "publication_date": meta.get("publication_date") or "Not available",
            "keywords": meta.get("keywords", ""),
            "category": category,
            "category_source": category_source,
            "metadata_source": meta.get("metadata_source", "None"),
            "duplicate_status": "UNIQUE",
            "duplicate_group": "",
            "warnings": file_warnings,
            "warning_text": "; ".join(file_warnings) if file_warnings else "None",
        })

    # Safe duplicate detection: (1) Exact SHA-256 content match, (2) Possible normalized title match
    by_hash: Dict[str, List[Dict[str, Any]]] = {}
    for rec in records:
        by_hash.setdefault(rec["sha256"], []).append(rec)

    duplicate_groups: List[Dict[str, Any]] = []
    group_idx = 1
    for digest, items in by_hash.items():
        if len(items) > 1:
            gid = f"DUP-{group_idx:02d}"
            group_idx += 1
            for rec in items:
                rec["duplicate_status"] = "EXACT_DUPLICATE"
                rec["duplicate_group"] = gid
                rec["warnings"].append(f"Exact content duplicate ({gid})")
                rec["warning_text"] = "; ".join(rec["warnings"])
            duplicate_groups.append({
                "group_id": gid,
                "type": "EXACT_DUPLICATE",
                "reason": f"Identical SHA-256 content hash ({digest[:12]}…)",
                "files": [i["relative_path"] for i in items],
            })

    # Possible title duplicates across distinct file contents
    by_title: Dict[str, List[Dict[str, Any]]] = {}
    for rec in records:
        norm = _normalize_title(rec["title_raw"])
        if len(norm) >= 6:
            by_title.setdefault(norm, []).append(rec)

    for norm_title, items in by_title.items():
        distinct_hashes = {i["sha256"] for i in items}
        if len(distinct_hashes) > 1:
            gid = f"TITLE-{group_idx:02d}"
            group_idx += 1
            for rec in items:
                if rec["duplicate_status"] == "UNIQUE":
                    rec["duplicate_status"] = "POSSIBLE_DUPLICATE_TITLE"
                    rec["duplicate_group"] = gid
                rec["warnings"].append(f"Possible duplicate title with different content ({gid})")
                rec["warning_text"] = "; ".join(rec["warnings"])
            duplicate_groups.append({
                "group_id": gid,
                "type": "POSSIBLE_DUPLICATE_TITLE",
                "reason": f"Matching title metadata ('{items[0]['title_raw']}') with different file contents.",
                "files": [i["relative_path"] for i in items],
            })

    category_counts: Dict[str, int] = {}
    for rec in records:
        cat = rec["category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1

    counts = {
        "total": len(records),
        "pdf_count": sum(1 for r in records if r["extension"] in PDF_EXTENSIONS),
        "supporting_count": sum(1 for r in records if r["extension"] not in PDF_EXTENSIONS),
        "duplicates": sum(1 for r in records if r["duplicate_status"] != "UNIQUE"),
        "exact_duplicates": sum(1 for r in records if r["duplicate_status"] == "EXACT_DUPLICATE"),
        "possible_duplicates": sum(1 for r in records if r["duplicate_status"] == "POSSIBLE_DUPLICATE_TITLE"),
        "missing_metadata": sum(
            1 for r in records
            if r["extension"] not in DATA_EXTENSIONS
            and (r["title"] == "Not available" or r["author"] == "Not available" or r["publication_date"] == "Not available")
        ),
        "categories": len(category_counts),
        "duplicate_groups": len(duplicate_groups),
        "skipped_files": skipped_files,
    }

    return {
        "workspace": str(workspace),
        "scanned_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "items": records,
        "counts": counts,
        "category_counts": category_counts,
        "duplicate_groups": duplicate_groups,
        "readable_folders": sorted(readable_folders),
    }


def generate_research_inventory_csv(
    inventory: Dict[str, Any],
    output_path: str | Path,
) -> str:
    """Write the organized research inventory to a clean UTF-8 CSV report."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "Filename",
        "Relative Path",
        "File Type",
        "Title",
        "Author",
        "Publication Date",
        "Subject / Category",
        "Category Source",
        "Metadata Source",
        "Size (KB)",
        "Duplicate Status",
        "Duplicate Group",
        "Metadata Warnings",
        "SHA-256 (short)",
    ]
    with output.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for item in inventory.get("items", []):
            writer.writerow({
                "Filename": item["filename"],
                "Relative Path": item["relative_path"],
                "File Type": item["file_type"],
                "Title": item["title"],
                "Author": item["author"],
                "Publication Date": item["publication_date"],
                "Subject / Category": item["category"],
                "Category Source": item["category_source"],
                "Metadata Source": item["metadata_source"],
                "Size (KB)": item["size_kb"],
                "Duplicate Status": item["duplicate_status"],
                "Duplicate Group": item["duplicate_group"] or "-",
                "Metadata Warnings": item["warning_text"],
                "SHA-256 (short)": item["sha256"][:16],
            })
    return str(output)


def _draw_footer(canvas, doc):
    canvas.saveState()
    page_w, _ = landscape(A4)
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(32, 28, page_w - 32, 28)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(32, 16, "RingForge · Research Paper Organizer · Originals are never modified, moved, or deleted.")
    canvas.drawRightString(page_w - 32, 16, f"Page {doc.page}")
    canvas.restoreState()


def generate_research_inventory_pdf(
    inventory: Dict[str, Any],
    output_path: str | Path,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate a landscape PDF research paper inventory report matching RingForge's theme."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    meta = metadata or {}
    counts = inventory.get("counts", {})
    items = inventory.get("items", [])
    dup_groups = inventory.get("duplicate_groups", [])

    doc = SimpleDocTemplate(
        str(output),
        pagesize=landscape(A4),
        rightMargin=32,
        leftMargin=32,
        topMargin=28,
        bottomMargin=40,
        title="Research Paper Inventory Report",
        author="RingForge",
    )

    content_w = landscape(A4)[0] - 64
    styles = getSampleStyleSheet()
    kicker_st = ParagraphStyle("RKicker", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.8, textColor=colors.HexColor("#A5B4FC"), spaceAfter=3)
    title_st = ParagraphStyle("RTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=WHITE, alignment=TA_LEFT, leading=22, spaceAfter=3)
    sub_st = ParagraphStyle("RSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#CBD5E1"))
    section_st = ParagraphStyle("RSec", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11, textColor=NAVY, spaceBefore=12, spaceAfter=5)
    body_st = ParagraphStyle("RBody", parent=styles["Normal"], fontName="Helvetica", fontSize=8.2, textColor=TEXT_DARK, leading=11)
    cell_st = ParagraphStyle("RCell", parent=styles["Normal"], fontName="Helvetica", fontSize=7.3, textColor=TEXT_DARK, leading=9.5)
    cell_bold = ParagraphStyle("RCellB", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.3, textColor=NAVY, leading=9.5)
    hdr_st = ParagraphStyle("RHdr", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.5, textColor=WHITE, leading=9.5)
    kpi_num = ParagraphStyle("RKNum", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=16, alignment=TA_CENTER, leading=19)
    kpi_lbl = ParagraphStyle("RKLbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=6.8, textColor=TEXT_MUTED, alignment=TA_CENTER)

    story: List[Any] = []

    banner = Table([
        [Paragraph("RINGFORGE · RESEARCH PAPER ORGANIZER RING", kicker_st)],
        [Paragraph("Research Paper Inventory Report", title_st)],
        [Paragraph(
            f"Generated: {_esc(datetime.now().strftime('%d %B %Y, %H:%M'))} &nbsp;·&nbsp; "
            f"Workflow: {_esc(meta.get('workflow_name', 'Research Paper Organizer'))} &nbsp;·&nbsp; "
            f"Workspace: {_esc(meta.get('workspace_name', Path(inventory.get('workspace', '')).name))}",
            sub_st,
        )],
    ], colWidths=[content_w])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LINEBEFORE", (0, 0), (0, -1), 4, INDIGO),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (0, 0), 12),
        ("BOTTOMPADDING", (0, 2), (0, 2), 12),
        ("TOPPADDING", (0, 1), (0, 2), 0),
        ("BOTTOMPADDING", (0, 0), (0, 1), 1),
    ]))
    story.append(banner)
    story.append(Spacer(1, 10))

    # KPI strip
    card_w = content_w / 5.0
    kpis = [
        ("TOTAL FILES", str(counts.get("total", 0)), INDIGO, INDIGO_LIGHT),
        ("PDF PAPERS", str(counts.get("pdf_count", 0)), BLUE, BLUE_BG),
        ("SUPPORTING DOCS", str(counts.get("supporting_count", 0)), GREEN, GREEN_BG),
        ("DUPLICATE FLAGS", str(counts.get("duplicates", 0)), RED, RED_BG),
        ("MISSING METADATA", str(counts.get("missing_metadata", 0)), AMBER, AMBER_BG),
    ]
    kpi_cells = []
    for label, val, fg, bg in kpis:
        inner = Table([
            [Paragraph(f'<font color="{fg.hexval()}">{val}</font>', kpi_num)],
            [Paragraph(label, kpi_lbl)],
        ], colWidths=[card_w - 8])
        inner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LINEABOVE", (0, 0), (-1, 0), 2.5, fg),
            ("BOX", (0, 0), (-1, -1), 0.35, BORDER),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
        ]))
        kpi_cells.append(inner)
    strip = Table([kpi_cells], colWidths=[card_w] * 5)
    strip.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    story.append(strip)

    # Duplicate summary
    story.append(Paragraph("Duplicate Detection Summary", section_st))
    if dup_groups:
        lines = [f"<b>{len(dup_groups)} duplicate group(s) detected.</b> Original files were NOT modified, moved, or deleted."]
        for g in dup_groups:
            lines.append(
                f"• <b>{_esc(g['group_id'])} ({_esc(g['type'])}):</b> {_esc(', '.join(g['files']))} — {_esc(g['reason'])}"
            )
        bg, fg = RED_BG, RED
    else:
        lines = ["No exact or title-based duplicate files detected."]
        bg, fg = GREEN_BG, GREEN
    dup_box = Table([[Paragraph("<br/>".join(lines), body_st)]], colWidths=[content_w])
    dup_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3, fg),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(dup_box)

    # Inventory table
    story.append(Paragraph("Organized Research Inventory", section_st))
    if items:
        col_w = [
            content_w * 0.14,  # Filename
            content_w * 0.18,  # Title
            content_w * 0.13,  # Author
            content_w * 0.08,  # Date
            content_w * 0.09,  # Type
            content_w * 0.12,  # Category
            content_w * 0.09,  # Duplicate
            content_w * 0.17,  # Warnings
        ]
        rows = [[
            Paragraph("Filename", hdr_st),
            Paragraph("Available Title", hdr_st),
            Paragraph("Author", hdr_st),
            Paragraph("Date", hdr_st),
            Paragraph("File Type", hdr_st),
            Paragraph("Subject / Category", hdr_st),
            Paragraph("Duplicate", hdr_st),
            Paragraph("Metadata Warnings", hdr_st),
        ]]
        tstyle = [
            ("BACKGROUND", (0, 0), (-1, 0), SLATE),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        for idx, it in enumerate(items, start=1):
            if idx % 2 == 0:
                tstyle.append(("BACKGROUND", (0, idx), (-1, idx), SURFACE))
            dup = it["duplicate_status"]
            dup_color = RED if dup == "EXACT_DUPLICATE" else (AMBER if dup != "UNIQUE" else GREEN)
            rows.append([
                Paragraph(_esc(it["filename"]), cell_bold),
                Paragraph(_esc(it["title"]), cell_st),
                Paragraph(_esc(it["author"]), cell_st),
                Paragraph(_esc(it["publication_date"]), cell_st),
                Paragraph(_esc(it["file_type"]), cell_st),
                Paragraph(_esc(it["category"]), cell_st),
                Paragraph(f'<font color="{dup_color.hexval()}"><b>{_esc(dup.replace("_", " "))}</b></font>', cell_st),
                Paragraph(_esc(it["warning_text"]), cell_st),
            ])
        tbl = Table(rows, repeatRows=1, colWidths=col_w)
        tbl.setStyle(TableStyle(tstyle))
        story.append(tbl)
    else:
        story.append(Paragraph("No PDF or supporting research documents found in this workspace.", body_st))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "Metadata policy: RingForge reports ONLY metadata genuinely embedded in source files or explicit document headers. "
        "Missing titles, authors, and publication dates are labeled 'Not available' rather than invented.",
        ParagraphStyle("RFootNote", parent=body_st, fontSize=7.3, textColor=TEXT_MUTED),
    ))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return str(output)


def _write_synthetic_pdf(
    path: Path,
    body_lines: List[str],
    title: Optional[str] = None,
    author: Optional[str] = None,
    subject: Optional[str] = None,
    keywords: Optional[str] = None,
    creation_date_pdf: Optional[str] = None,
) -> None:
    """Create a real, valid, synthetic PDF with controlled metadata (using ReportLab)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    c = pdf_canvas.Canvas(str(path), pagesize=A4)
    if title is not None:
        c.setTitle(title)
    if author is not None:
        c.setAuthor(author)
    if subject is not None:
        c.setSubject(subject)
    if keywords is not None:
        c.setKeywords(keywords)
    y = 780
    c.setFont("Helvetica-Bold", 13)
    for i, line in enumerate(body_lines):
        if i == 1:
            c.setFont("Helvetica", 10)
        c.drawString(54, y, line)
        y -= 18
    c.showPage()
    c.save()

    # Optionally patch CreationDate to a clean deterministic synthetic date
    if creation_date_pdf:
        raw = path.read_bytes()
        raw = re.sub(rb"/CreationDate\s*\([^)]*\)", f"/CreationDate ({creation_date_pdf})".encode("ascii"), raw)
        path.write_bytes(raw)


def create_sample_research_workspace(target_dir: str | Path) -> Path:
    """Generate a synthetic research workspace for demonstrating Research Paper Organizer."""
    root = Path(target_dir)
    papers_dir = root / "Papers"
    refs_dir = root / "References"
    reports_dir = root / "Reports"
    papers_dir.mkdir(parents=True, exist_ok=True)
    refs_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    # 1. Paper with full embedded metadata
    p1 = papers_dir / "efficient_graph_algorithms.pdf"
    _write_synthetic_pdf(
        p1,
        ["Synthetic Research Paper: Efficient Graph Algorithms", "Fictional demo document for RingForge testing."],
        title="Efficient Graph Algorithms for Sparse Networks",
        author="A. Sharma, R. Patel",
        subject="Algorithms & Theory",
        keywords="graph theory, optimization, sparse networks",
        creation_date_pdf="D:20260415100000Z",
    )

    # 2. Exact byte-for-byte duplicate under a different filename
    (papers_dir / "graph_algorithms_copy.pdf").write_bytes(p1.read_bytes())

    # 3. Paper with missing author & missing custom subject (tests honest metadata warnings)
    _write_synthetic_pdf(
        papers_dir / "zero_trust_survey.pdf",
        ["Synthetic Survey: Zero Trust Network Security", "Author intentionally omitted in PDF metadata."],
        title="Zero Trust Security Architecture Survey",
        author="",
        subject="",
        keywords="security, zero trust",
        creation_date_pdf="D:20260820120000Z",
    )

    # 4. Same title as #1 but different file content (tests POSSIBLE_DUPLICATE_TITLE)
    _write_synthetic_pdf(
        papers_dir / "efficient_graph_algorithms_v2.pdf",
        ["Synthetic Preprint v2: Efficient Graph Algorithms", "Updated content with different SHA-256 hash."],
        title="Efficient Graph Algorithms for Sparse Networks",
        author="A. Sharma, R. Patel",
        subject="Algorithms & Theory",
        creation_date_pdf="D:20260902090000Z",
    )

    # 5. Supporting research note (.txt) with explicit headers
    (refs_dir / "transformer_reading_notes.txt").write_text(
        "Title: Attention Mechanisms in Compact Transformers\n"
        "Author: Synthetic Study Group\n"
        "Date: 2026-10-12\n"
        "Subject: Machine Learning & AI\n"
        "Keywords: transformer, neural network, nlp\n\n"
        "Key takeaway: Fictional reading summary for RingForge demo.\n",
        encoding="utf-8",
    )

    # 6. Supporting BibTeX reference file (.bib)
    (refs_dir / "references.bib").write_text(
        "@article{demo2026db,\n"
        "  title = {Adaptive Query Optimization in Distributed Databases},\n"
        "  author = {K. Verma and L. Chen},\n"
        "  year = {2026},\n"
        "  keywords = {database, query optimization}\n"
        "}\n",
        encoding="utf-8",
    )

    # 7. Supporting note missing all metadata (verifies zero fabrication)
    (refs_dir / "unstructured_draft.md").write_text(
        "# Rough Reading Notes\n\nJust a short synthetic memo with no title/author/date headers.\n",
        encoding="utf-8",
    )

    return root
