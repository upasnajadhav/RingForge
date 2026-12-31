"""Professional PDF academic report generation using ReportLab."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.models import format_duration
from core.planner import parse_date_string

# Color Palette (aligned with RingForge UI)
NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#1E293B")
INDIGO = colors.HexColor("#4F46E5")
INDIGO_LIGHT = colors.HexColor("#EEF2FF")
PURPLE = colors.HexColor("#7C3AED")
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


def _esc(value: Any) -> str:
    return escape(str(value if value is not None else ""))


def parse_deadline(value: Any) -> Optional[date]:
    """Parse supported deadline string formats into a date object."""
    return parse_date_string(value)


def classify_assignment(item: Dict[str, Any], today: Optional[date] = None) -> str:
    """Classify an assignment as COMPLETED, OVERDUE, UPCOMING, or UNCONFIRMED."""
    ref_today = today or date.today()
    status = str(item.get("status", "")).strip().lower()
    deadline_text = str(item.get("due_date", "")).strip()

    if status == "completed":
        return "COMPLETED"

    if deadline_text.lower() in (
        "", "unconfirmed", "needs confirmation", "missing", "not available", "none", "n/a"
    ):
        return "UNCONFIRMED"

    deadline = parse_deadline(deadline_text)
    if deadline is None:
        return "UNCONFIRMED"

    if deadline < ref_today:
        return "OVERDUE"

    return "UPCOMING"


def _status_colors(status: str):
    if status == "COMPLETED":
        return GREEN, GREEN_BG
    if status == "OVERDUE":
        return RED, RED_BG
    if status == "UPCOMING":
        return BLUE, BLUE_BG
    return AMBER, AMBER_BG


def _make_progress_drawing(
    total: int,
    completed: int,
    upcoming: int,
    overdue: int,
    unconfirmed: int,
    width: float = 523.0,
) -> Drawing:
    """Render a crisp stacked horizontal progress bar."""
    height = 30
    d = Drawing(width, height)
    bar_y = 12
    bar_h = 12

    if total <= 0:
        d.add(Rect(0, bar_y, width, bar_h, fillColor=colors.HexColor("#E2E8F0"), strokeColor=None, rx=4, ry=4))
        d.add(String(0, 0, "No assignments to visualize", fontSize=7.5, fillColor=TEXT_MUTED))
        return d

    segments = [
        ("Completed", completed, GREEN),
        ("Upcoming", upcoming, BLUE),
        ("Overdue", overdue, RED),
        ("Unconfirmed", unconfirmed, AMBER),
    ]

    x = 0.0
    for _, count, color in segments:
        if count <= 0:
            continue
        seg_w = (count / total) * width
        d.add(Rect(x, bar_y, seg_w, bar_h, fillColor=color, strokeColor=WHITE, strokeWidth=0.6))
        x += seg_w

    pct = (completed / total) * 100
    d.add(
        String(
            0,
            0,
            f"Completion Rate: {pct:.0f}%  |  Completed ({completed}) · Upcoming ({upcoming}) · Overdue ({overdue}) · Unconfirmed ({unconfirmed})",
            fontSize=7.5,
            fillColor=TEXT_MUTED,
        )
    )
    return d


def _draw_footer(canvas, doc):
    canvas.saveState()
    page_w, _ = A4
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(36, 30, page_w - 36, 30)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(36, 18, "RingForge · Build Once. Share Forever. · Generated from synthetic/approved workspace data")
    canvas.drawRightString(page_w - 36, 18, f"Page {doc.page}")
    canvas.restoreState()


def generate_report(
    assignments: List[Dict[str, Any]],
    output_path: str | Path,
    metadata: Optional[Dict[str, Any]] = None,
    today_override: Optional[date] = None,
) -> str:
    """Generate a professionally styled Weekly Academic Progress Report PDF."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    meta = metadata or {}
    today = today_override or date.today()
    generated_ts = datetime.now().strftime("%d %B %Y, %H:%M")

    workflow_name = meta.get("workflow_name", "Weekly Academic Progress Report Ring")
    workspace_label = meta.get("workspace_name", "Connected Workspace")
    auto_seconds = meta.get("auto_duration_seconds")
    manual_seconds = meta.get("manual_estimate_seconds")

    classified: List[Dict[str, Any]] = []
    overdue_items: List[Dict[str, Any]] = []
    warning_items: List[str] = []

    for item in assignments:
        report_status = classify_assignment(item, today)
        parsed = parse_deadline(item.get("due_date", ""))
        days_delta = (parsed - today).days if parsed else None
        enriched = {
            **item,
            "report_status": report_status,
            "days_delta": days_delta,
        }
        classified.append(enriched)

        if report_status == "OVERDUE":
            overdue_items.append(enriched)

        if report_status == "UNCONFIRMED":
            warning_items.append(
                f"{item.get('name', 'Unknown')}: Deadline is unconfirmed ({item.get('deadline_source', 'unresolved')})."
            )
        elif item.get("deadline_issue") and not item.get("deadline_confirmed"):
            warning_items.append(
                f"{item.get('name', 'Unknown')}: {item.get('deadline_warning', 'Deadline requires review.')}"
            )
        if item.get("status_warning"):
            warning_items.append(
                f"{item.get('name', 'Unknown')}: {item['status_warning']}"
            )

    total = len(classified)
    completed = sum(1 for i in classified if i["report_status"] == "COMPLETED")
    upcoming = sum(1 for i in classified if i["report_status"] == "UPCOMING")
    overdue = sum(1 for i in classified if i["report_status"] == "OVERDUE")
    unconfirmed = sum(1 for i in classified if i["report_status"] == "UNCONFIRMED")

    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=32,
        bottomMargin=44,
        title="Weekly Academic Progress Report",
        author="RingForge",
    )

    content_w = A4[0] - 72  # 523.28 pt
    styles = getSampleStyleSheet()

    banner_kicker = ParagraphStyle(
        "BannerKicker", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8, textColor=colors.HexColor("#A5B4FC"), spaceAfter=4,
    )
    banner_title = ParagraphStyle(
        "BannerTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=20, textColor=WHITE, alignment=TA_LEFT, leading=24, spaceAfter=4,
    )
    banner_sub = ParagraphStyle(
        "BannerSub", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, textColor=colors.HexColor("#CBD5E1"), leading=13,
    )
    section_h = ParagraphStyle(
        "SectionH", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=12, textColor=NAVY, spaceBefore=14, spaceAfter=6,
    )
    body = ParagraphStyle(
        "Body", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, textColor=TEXT_DARK, leading=13,
    )
    body_muted = ParagraphStyle(
        "BodyMuted", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.2, textColor=TEXT_MUTED, leading=11.5,
    )
    cell_style = ParagraphStyle(
        "Cell", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.2, textColor=TEXT_DARK, leading=11,
    )
    cell_bold = ParagraphStyle(
        "CellBold", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.4, textColor=NAVY, leading=11,
    )
    header_cell = ParagraphStyle(
        "HeaderCell", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, textColor=WHITE, leading=10,
    )
    kpi_num = ParagraphStyle(
        "KpiNum", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=18, alignment=TA_CENTER, leading=21,
    )
    kpi_label = ParagraphStyle(
        "KpiLabel", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=7.2, textColor=TEXT_MUTED, alignment=TA_CENTER, spaceBefore=2,
    )

    story: List[Any] = []

    # ---------- HERO BANNER ----------
    banner_data = [[
        Paragraph("RINGFORGE · AUTOMATED ACADEMIC PROGRESS RING", banner_kicker),
    ], [
        Paragraph("Weekly Academic Progress Report", banner_title),
    ], [
        Paragraph(
            f"Generated: {_esc(generated_ts)} &nbsp;·&nbsp; Workflow: {_esc(workflow_name)} &nbsp;·&nbsp; Workspace: {_esc(workspace_label)}",
            banner_sub,
        ),
    ]]
    banner = Table(banner_data, colWidths=[content_w])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LINEBEFORE", (0, 0), (0, -1), 4, INDIGO),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (0, 0), 14),
        ("BOTTOMPADDING", (0, 0), (0, 0), 0),
        ("TOPPADDING", (0, 1), (0, 1), 0),
        ("BOTTOMPADDING", (0, 1), (0, 1), 2),
        ("TOPPADDING", (0, 2), (0, 2), 0),
        ("BOTTOMPADDING", (0, 2), (0, 2), 14),
    ]))
    story.append(banner)
    story.append(Spacer(1, 14))

    # ---------- KPI CARDS ----------
    card_w = content_w / 5.0
    kpis = [
        ("TOTAL", str(total), INDIGO, INDIGO_LIGHT),
        ("COMPLETED", str(completed), GREEN, GREEN_BG),
        ("UPCOMING", str(upcoming), BLUE, BLUE_BG),
        ("OVERDUE", str(overdue), RED, RED_BG),
        ("UNCONFIRMED", str(unconfirmed), AMBER, AMBER_BG),
    ]
    kpi_cells = []
    for label, val, fg, bg in kpis:
        inner = Table(
            [
                [Paragraph(f'<font color="{fg.hexval()}">{val}</font>', kpi_num)],
                [Paragraph(label, kpi_label)],
            ],
            colWidths=[card_w - 8],
        )
        inner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LINEABOVE", (0, 0), (-1, 0), 2.5, fg),
            ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
            ("TOPPADDING", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
            ("TOPPADDING", (0, 1), (-1, 1), 0),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
        ]))
        kpi_cells.append(inner)

    kpi_strip = Table([kpi_cells], colWidths=[card_w] * 5)
    kpi_strip.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(kpi_strip)
    story.append(Spacer(1, 14))

    # ---------- PROGRESS VISUAL ----------
    story.append(Paragraph("Progress Overview", section_h))
    story.append(_make_progress_drawing(total, completed, upcoming, overdue, unconfirmed, width=content_w))
    story.append(Spacer(1, 8))

    if auto_seconds is not None and manual_seconds is not None:
        saved = max(0.0, manual_seconds - auto_seconds)
        eff_table = Table([[
            Paragraph(
                f"<b>Automation Efficiency:</b> Generated in <b>{_esc(format_duration(auto_seconds))}</b> "
                f"(estimated manual effort: {_esc(format_duration(manual_seconds))} — approx. "
                f"<b>{_esc(format_duration(saved))}</b> saved).",
                body_muted,
            )
        ]], colWidths=[content_w])
        eff_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), INDIGO_LIGHT),
            ("LINEBEFORE", (0, 0), (0, -1), 3, INDIGO),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(eff_table)
        story.append(Spacer(1, 4))

    # ---------- OVERDUE ANALYSIS ----------
    story.append(Paragraph("Overdue Assignment Analysis", section_h))
    if overdue_items:
        lines = [
            f"<b>Attention:</b> {len(overdue_items)} assignment(s) have passed their deadline and are not marked completed."
        ]
        for ov in overdue_items:
            days_late = abs(ov["days_delta"]) if ov["days_delta"] is not None else 0
            lines.append(
                f"• <b>{_esc(ov.get('name', 'Unknown'))}</b> — Due {_esc(ov.get('due_date'))} "
                f"({days_late} day(s) overdue)"
            )
        alert_bg, alert_fg = RED_BG, RED
    else:
        lines = ["No overdue assignments detected as of today (" + today.strftime("%d %B %Y") + ")."]
        alert_bg, alert_fg = GREEN_BG, GREEN

    alert_box = Table([[Paragraph("<br/>".join(lines), body)]], colWidths=[content_w])
    alert_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), alert_bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3, alert_fg),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(alert_box)

    # ---------- WARNINGS ----------
    if warning_items:
        story.append(Paragraph("Data & Deadline Warnings", section_h))
        warn_html = "<br/>".join(f"• {_esc(w)}" for w in warning_items)
        warn_box = Table([[Paragraph(warn_html, body)]], colWidths=[content_w])
        warn_box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
            ("LINEBEFORE", (0, 0), (0, -1), 3, AMBER),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(warn_box)

    # ---------- DETAILED ASSIGNMENT TABLE ----------
    story.append(Paragraph("Detailed Assignment Status", section_h))

    if classified:
        col_widths = [
            content_w * 0.30,
            content_w * 0.14,
            content_w * 0.15,
            content_w * 0.25,
            content_w * 0.16,
        ]
        table_data = [[
            Paragraph("Assignment", header_cell),
            Paragraph("Folder", header_cell),
            Paragraph("Deadline", header_cell),
            Paragraph("Deadline Source", header_cell),
            Paragraph("Status", header_cell),
        ]]
        t_style = [
            ("BACKGROUND", (0, 0), (-1, 0), SLATE),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]

        for idx, item in enumerate(classified, start=1):
            st = item["report_status"]
            fg, bg = _status_colors(st)
            if idx % 2 == 0:
                t_style.append(("BACKGROUND", (0, idx), (3, idx), SURFACE))
            t_style.append(("BACKGROUND", (4, idx), (4, idx), bg))

            status_p = Paragraph(
                f'<b><font color="{fg.hexval()}">{_esc(st)}</font></b>',
                ParagraphStyle("StCell", parent=cell_style, alignment=TA_CENTER, fontSize=7.6),
            )
            table_data.append([
                Paragraph(_esc(item.get("name", "Unknown")), cell_bold),
                Paragraph(_esc(item.get("folder", "-")), cell_style),
                Paragraph(_esc(item.get("due_date", "Unconfirmed")), cell_style),
                Paragraph(_esc(item.get("deadline_source", "-")), body_muted),
                status_p,
            ])

        assignment_table = Table(table_data, repeatRows=1, colWidths=col_widths)
        assignment_table.setStyle(TableStyle(t_style))
        story.append(assignment_table)
    else:
        story.append(Paragraph("No assignments were found in the connected workspace.", body_muted))

    # ---------- ASSIGNMENT DESCRIPTIONS ----------
    story.append(Paragraph("Assignment Details & Descriptions", section_h))
    if classified:
        for item in classified:
            st = item["report_status"]
            fg, bg = _status_colors(st)
            detail_lines = [
                f'<b>{_esc(item.get("name", "Unknown"))}</b> &nbsp;&nbsp;'
                f'<font color="{fg.hexval()}" size="7.5"><b>[{_esc(st)}]</b></font>',
                f'<font color="#475569" size="8">File: {_esc(item.get("relative_path", item.get("file", "-")))} · '
                f'Deadline: {_esc(item.get("due_date", "Unconfirmed"))} · '
                f'Reported Status: {_esc(item.get("status", "Unknown"))}</font>',
                f'<font size="8.6">{_esc(item.get("task", "Not specified"))}</font>',
            ]
            card = Table([[Paragraph("<br/>".join(detail_lines), body)]], colWidths=[content_w])
            card.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), SURFACE),
                ("LINEBEFORE", (0, 0), (0, -1), 3, fg),
                ("BOX", (0, 0), (-1, -1), 0.35, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(card)
            story.append(Spacer(1, 6))
    else:
        story.append(Paragraph("No assignment descriptions available.", body_muted))

    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "Generated securely by RingForge using permission-controlled read/write boundaries. "
        "All deadline decisions reflect explicit workspace data or user confirmation.",
        body_muted,
    ))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return str(output)
