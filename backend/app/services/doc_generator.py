"""Document automation service generating PDF (ReportLab) and Word (.docx) bytes."""

import html
import io
import re
from datetime import date
from typing import Any, Dict, List

from docx import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY_HEX = "0F172A"
VIOLET_HEX = "6D28D9"
VIOLET_SOFT_HEX = "F5F3FF"
BORDER_HEX = "CBD5E1"
MUTED_HEX = "64748B"
ROW_ALT_HEX = "F8FAFC"

NAVY_RL = colors.HexColor(f"#{NAVY_HEX}")
VIOLET_RL = colors.HexColor(f"#{VIOLET_HEX}")
VIOLET_SOFT_RL = colors.HexColor(f"#{VIOLET_SOFT_HEX}")
BORDER_RL = colors.HexColor(f"#{BORDER_HEX}")
MUTED_RL = colors.HexColor(f"#{MUTED_HEX}")
ROW_ALT_RL = colors.HexColor(f"#{ROW_ALT_HEX}")


def sanitize_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", name.strip()).strip("_")[:80] or "HR_Document"


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def _fmt_due(val: Any) -> str:
    s = str(val or "").strip()
    return s if s else "Not set"


def build_meeting_minutes_payload(
    employee: Dict[str, Any],
    meeting: Dict[str, Any],
    action_items: List[Dict[str, Any]],
) -> Dict[str, Any]:
    return {
        "doc_type": "Meeting Minutes",
        "title": f"Meeting Minutes — {meeting.get('title', 'HR Meeting')}",
        "generated_date": date.today().isoformat(),
        "employee": {
            "name": employee.get("name", ""),
            "employee_id": employee.get("employee_id", ""),
            "email": employee.get("email", ""),
            "department": employee.get("department", ""),
            "designation": employee.get("designation", ""),
            "manager_name": employee.get("manager_name", ""),
        },
        "meeting": {
            "title": meeting.get("title", ""),
            "meeting_date": meeting.get("meeting_date", date.today().isoformat()),
            "meeting_type": meeting.get("meeting_type", "1:1 Check-in"),
            "sentiment": meeting.get("sentiment", "Neutral"),
            "ai_source": meeting.get("ai_source", "Offline Rules Engine"),
            "summary": meeting.get("summary", ""),
            "key_points": meeting.get("key_points", []),
            "raw_notes": meeting.get("raw_notes", ""),
        },
        "action_items": [
            {
                "title": t.get("title", ""),
                "responsible_person": t.get("responsible_person", "HR"),
                "due_date": t.get("due_date") or None,
                "priority": t.get("priority", "Medium"),
                "status": t.get("status", "Pending"),
            }
            for t in action_items
        ],
    }


def build_interaction_report_payload(
    employee: Dict[str, Any],
    meetings: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    today_iso = date.today().isoformat()
    completed = sum(1 for t in tasks if t.get("status") == "Completed")
    pending = sum(1 for t in tasks if t.get("status") != "Completed")
    overdue = sum(
        1 for t in tasks
        if t.get("status") != "Completed" and t.get("due_date") and t["due_date"] < today_iso
    )
    return {
        "doc_type": "HR Interaction Report",
        "title": f"HR Interaction Report — {employee.get('name', 'Employee')}",
        "generated_date": today_iso,
        "employee": {
            "name": employee.get("name", ""),
            "employee_id": employee.get("employee_id", ""),
            "email": employee.get("email", ""),
            "department": employee.get("department", ""),
            "designation": employee.get("designation", ""),
            "manager_name": employee.get("manager_name", ""),
            "status": employee.get("status", "Active"),
        },
        "metrics": {
            "total_meetings": len(meetings),
            "total_tasks": len(tasks),
            "completed_tasks": completed,
            "pending_tasks": pending,
            "overdue_tasks": overdue,
        },
        "meetings": [
            {
                "title": m.get("title", ""),
                "meeting_date": m.get("meeting_date", ""),
                "meeting_type": m.get("meeting_type", ""),
                "sentiment": m.get("sentiment", "Neutral"),
                "summary": m.get("summary", ""),
                "key_points": m.get("key_points", []),
            }
            for m in meetings
        ],
        "action_items": [
            {
                "title": t.get("title", ""),
                "responsible_person": t.get("responsible_person", "HR"),
                "due_date": t.get("due_date") or None,
                "priority": t.get("priority", "Medium"),
                "status": t.get("status", "Pending"),
            }
            for t in tasks
        ],
    }


def _pdf_footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(BORDER_RL)
    canvas.setLineWidth(0.5)
    canvas.line(1.6 * cm, 1.5 * cm, A4[0] - 1.6 * cm, 1.5 * cm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED_RL)
    canvas.drawString(1.6 * cm, 1.0 * cm, "HR Connect AI • Confidential Internal HR Record")
    canvas.drawRightString(A4[0] - 1.6 * cm, 1.0 * cm, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_bytes(payload: Dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=2.0 * cm,
        title=payload.get("title", "HR Connect AI Document"),
        author="HR Connect AI",
    )
    styles = getSampleStyleSheet()
    st_brand = ParagraphStyle("b", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.HexColor("#C4B5FD"), spaceAfter=2)
    st_title = ParagraphStyle("t", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=colors.white, spaceAfter=2)
    st_sub = ParagraphStyle("s", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#CBD5E1"))
    st_sec = ParagraphStyle("sec", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11, textColor=NAVY_RL, spaceBefore=14, spaceAfter=6)
    st_body = ParagraphStyle("bd", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, leading=14, textColor=colors.HexColor("#1E293B"))
    st_small = ParagraphStyle("sm", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=colors.HexColor("#334155"))
    st_lbl = ParagraphStyle("lb", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.5, textColor=MUTED_RL)
    st_th = ParagraphStyle("th", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white)
    st_kpi = ParagraphStyle("kv", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=15, textColor=NAVY_RL, alignment=1)
    st_kl = ParagraphStyle("kl", parent=styles["Normal"], fontName="Helvetica", fontSize=7.5, textColor=MUTED_RL, alignment=1)

    story: List[Any] = []
    uw = A4[0] - 3.2 * cm
    doc_type = payload.get("doc_type", "Meeting Minutes")
    emp = payload.get("employee", {})

    banner = Table([[[
        Paragraph("HR CONNECT AI  •  OFFICIAL RECORD", st_brand),
        Paragraph(_esc(payload.get("title", doc_type)), st_title),
        Paragraph(f"Document Type: {_esc(doc_type)}  |  Generated: {_esc(payload.get('generated_date', date.today().isoformat()))}", st_sub),
    ]]], colWidths=[uw])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY_RL),
        ("LINEBELOW", (0, 0), (-1, -1), 4, VIOLET_RL),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ("LEFTPADDING", (0, 0), (-1, -1), 18),
        ("RIGHTPADDING", (0, 0), (-1, -1), 18),
    ]))
    story.append(banner)
    story.append(Spacer(1, 14))

    meta = Table([
        [Paragraph("EMPLOYEE NAME", st_lbl), Paragraph("EMPLOYEE ID", st_lbl), Paragraph("DEPARTMENT", st_lbl)],
        [Paragraph(_esc(emp.get("name", "—")), st_body), Paragraph(_esc(emp.get("employee_id", "—")), st_body), Paragraph(_esc(emp.get("department", "—")), st_body)],
        [Paragraph("DESIGNATION", st_lbl), Paragraph("EMAIL", st_lbl), Paragraph("REPORTING MANAGER", st_lbl)],
        [Paragraph(_esc(emp.get("designation", "—")), st_body), Paragraph(_esc(emp.get("email", "—")), st_body), Paragraph(_esc(emp.get("manager_name") or "Not Assigned"), st_body)],
    ], colWidths=[uw * 0.36, uw * 0.32, uw * 0.32])
    meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ROW_ALT_RL),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_RL),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, 0), 10),
        ("TOPPADDING", (0, 2), (-1, 2), 8),
        ("BOTTOMPADDING", (0, 3), (-1, 3), 10),
    ]))
    story.append(meta)

    if doc_type == "Meeting Minutes":
        m = payload.get("meeting", {})
        story.append(Spacer(1, 8))
        strip = Table([[
            Paragraph(f"<b>Date:</b> {_esc(m.get('meeting_date', '—'))}", st_small),
            Paragraph(f"<b>Category:</b> {_esc(m.get('meeting_type', '—'))}", st_small),
            Paragraph(f"<b>Sentiment:</b> {_esc(m.get('sentiment', 'Neutral'))}", st_small),
            Paragraph(f"<b>Engine:</b> {_esc(m.get('ai_source', '—'))}", st_small),
        ]], colWidths=[uw * 0.25] * 4)
        strip.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), VIOLET_SOFT_RL),
            ("LINEBEFORE", (0, 0), (0, -1), 3, VIOLET_RL),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDD6FE")),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(strip)

        story.append(Paragraph("Executive Summary", st_sec))
        story.append(HRFlowable(width="100%", thickness=1, color=VIOLET_RL, spaceAfter=6))
        story.append(Paragraph(_esc(m.get("summary", "")), st_body))

        kps = m.get("key_points") or []
        if kps:
            story.append(Paragraph("Key Discussion Points", st_sec))
            story.append(HRFlowable(width="100%", thickness=1, color=BORDER_RL, spaceAfter=6))
            for kp in kps:
                story.append(Paragraph(f"<font color='#{VIOLET_HEX}'>•</font>&nbsp;&nbsp;{_esc(kp)}", st_body))
                story.append(Spacer(1, 3))

        _append_pdf_tasks(story, payload.get("action_items") or [], uw, st_sec, st_th, st_small)

        story.append(Spacer(1, 20))
        sig = Table([
            [Paragraph("PREPARED BY (HR)", st_lbl), Paragraph("REVIEWED / APPROVED BY", st_lbl)],
            [Paragraph("______________________________", st_small), Paragraph("______________________________", st_small)],
            [Paragraph("Signature &amp; Date", st_lbl), Paragraph("Signature &amp; Date", st_lbl)],
        ], colWidths=[uw * 0.5, uw * 0.5])
        story.append(sig)
    else:
        metrics = payload.get("metrics", {})
        story.append(Spacer(1, 12))
        kt = Table([
            [Paragraph(str(metrics.get(k, 0)), st_kpi) for k in ("total_meetings", "total_tasks", "completed_tasks", "pending_tasks", "overdue_tasks")],
            [Paragraph(lbl, st_kl) for lbl in ("MEETINGS", "TOTAL TASKS", "COMPLETED", "PENDING", "OVERDUE")],
        ], colWidths=[uw / 5.0] * 5)
        kt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), VIOLET_SOFT_RL),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#DDD6FE")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_RL),
            ("TOPPADDING", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
        ]))
        story.append(kt)

        story.append(Paragraph("Interaction History", st_sec))
        story.append(HRFlowable(width="100%", thickness=1, color=VIOLET_RL, spaceAfter=6))
        meetings = payload.get("meetings") or []
        if not meetings:
            story.append(Paragraph("No meetings recorded for this employee yet.", st_body))
        else:
            for idx, m in enumerate(meetings, 1):
                ht = Table([[
                    Paragraph(f"<b>{idx}. {_esc(m.get('title', 'Meeting'))}</b>", st_body),
                    Paragraph(f"{_esc(m.get('meeting_date', ''))} | {_esc(m.get('meeting_type', ''))}", ParagraphStyle("r", parent=st_small, alignment=2, textColor=MUTED_RL)),
                ]], colWidths=[uw * 0.62, uw * 0.38])
                ht.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), ROW_ALT_RL),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, VIOLET_RL),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]))
                story.append(ht)
                story.append(Spacer(1, 3))
                story.append(Paragraph(_esc(m.get("summary", "")), st_small))
                story.append(Spacer(1, 8))

        _append_pdf_tasks(story, payload.get("action_items") or [], uw, st_sec, st_th, st_small)

    doc.build(story, onFirstPage=_pdf_footer, onLaterPages=_pdf_footer)
    return buffer.getvalue()


def _append_pdf_tasks(story, action_items, uw, st_sec, st_th, st_small):
    story.append(Paragraph("Action Items &amp; Follow-up Tracker", st_sec))
    story.append(HRFlowable(width="100%", thickness=1, color=VIOLET_RL, spaceAfter=6))
    if not action_items:
        story.append(Paragraph("No action items recorded.", st_small))
        return
    rows = [[Paragraph(h, st_th) for h in ("#", "Action Item", "Responsible", "Deadline", "Priority", "Status")]]
    for idx, it in enumerate(action_items, 1):
        rows.append([
            Paragraph(str(idx), st_small),
            Paragraph(_esc(it.get("title", "")), st_small),
            Paragraph(_esc(it.get("responsible_person", "HR")), st_small),
            Paragraph(_esc(_fmt_due(it.get("due_date"))), st_small),
            Paragraph(_esc(it.get("priority", "Medium")), st_small),
            Paragraph(_esc(it.get("status", "Pending")), st_small),
        ])
    t = Table(rows, colWidths=[uw * 0.05, uw * 0.36, uw * 0.19, uw * 0.15, uw * 0.12, uw * 0.13], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY_RL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT_RL]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_RL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t)


def _shade(cell, hex_color: str):
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))


def _margins(cell, top=90, bottom=90, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        n = OxmlElement(f"w:{side}")
        n.set(qn("w:w"), str(val))
        n.set(qn("w:type"), "dxa")
        tcMar.append(n)
    tcPr.append(tcMar)


def _borders(table, color=BORDER_HEX, sz="4"):
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    ))


def _heading(doc: DocxDocument, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)
    r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    p._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="3" w:color="{VIOLET_HEX}"/></w:pBdr>'
    ))


def _docx_tasks(doc: DocxDocument, items: List[Dict[str, Any]]):
    _heading(doc, "Action Items & Follow-up Tracker")
    if not items:
        doc.add_paragraph("No action items recorded.")
        return
    tbl = doc.add_table(rows=1, cols=6)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(tbl)
    headers = ["#", "Action Item", "Responsible", "Deadline", "Priority", "Status"]
    widths = [Inches(0.35), Inches(2.55), Inches(1.3), Inches(1.0), Inches(0.8), Inches(0.9)]
    for i, h in enumerate(headers):
        c = tbl.rows[0].cells[i]
        c.width = widths[i]
        _shade(c, NAVY_HEX)
        _margins(c, 85, 85, 90, 90)
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for idx, it in enumerate(items, 1):
        row = tbl.add_row()
        vals = [str(idx), it.get("title", ""), it.get("responsible_person", "HR"), _fmt_due(it.get("due_date")), it.get("priority", "Medium"), it.get("status", "Pending")]
        bg = ROW_ALT_HEX if idx % 2 == 0 else "FFFFFF"
        for i, v in enumerate(vals):
            c = row.cells[i]
            c.width = widths[i]
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _shade(c, bg)
            _margins(c, 75, 75, 90, 90)
            r = c.paragraphs[0].add_run(str(v))
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)


def generate_docx_bytes(payload: Dict[str, Any]) -> bytes:
    doc = DocxDocument()
    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.6)
        sec.left_margin = Inches(0.65)
        sec.right_margin = Inches(0.65)
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fr = fp.add_run(f"HR Connect AI • Confidential Internal HR Record • Generated {payload.get('generated_date', date.today().isoformat())}")
        fr.font.size = Pt(8)
        fr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)

    doc_type = payload.get("doc_type", "Meeting Minutes")
    emp = payload.get("employee", {})

    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bc = banner.rows[0].cells[0]
    _shade(bc, NAVY_HEX)
    _margins(bc, 200, 180, 220, 220)
    bc._tc.get_or_add_tcPr().append(parse_xml(
        f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="24" w:space="0" w:color="{VIOLET_HEX}"/></w:tcBorders>'
    ))
    p1 = bc.paragraphs[0]
    r1 = p1.add_run("HR CONNECT AI  •  OFFICIAL RECORD")
    r1.bold = True
    r1.font.size = Pt(8.5)
    r1.font.color.rgb = RGBColor(0xC4, 0xB5, 0xFD)
    p2 = bc.add_paragraph()
    r2 = p2.add_run(payload.get("title", doc_type))
    r2.bold = True
    r2.font.size = Pt(16)
    r2.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    p3 = bc.add_paragraph()
    r3 = p3.add_run(f"Document Type: {doc_type}  |  Generated: {payload.get('generated_date', date.today().isoformat())}")
    r3.font.size = Pt(9)
    r3.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    meta = doc.add_table(rows=2, cols=3)
    meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(meta)
    fields = [
        ("EMPLOYEE NAME", emp.get("name", "—")),
        ("EMPLOYEE ID", emp.get("employee_id", "—")),
        ("DEPARTMENT", emp.get("department", "—")),
        ("DESIGNATION", emp.get("designation", "—")),
        ("EMAIL", emp.get("email", "—")),
        ("REPORTING MANAGER", emp.get("manager_name") or "Not Assigned"),
    ]
    for idx, (lbl, val) in enumerate(fields):
        c = meta.rows[idx // 3].cells[idx % 3]
        _shade(c, ROW_ALT_HEX)
        _margins(c, 85, 85, 110, 110)
        p = c.paragraphs[0]
        rl = p.add_run(lbl + "\n")
        rl.bold = True
        rl.font.size = Pt(7.5)
        rl.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
        rv = p.add_run(str(val))
        rv.font.size = Pt(9.5)
        rv.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    if doc_type == "Meeting Minutes":
        m = payload.get("meeting", {})
        doc.add_paragraph().paragraph_format.space_after = Pt(2)
        strip = doc.add_table(rows=1, cols=4)
        strip.alignment = WD_TABLE_ALIGNMENT.CENTER
        _borders(strip, color="DDD6FE", sz="4")
        for i, (k, v) in enumerate([
            ("Date", m.get("meeting_date", "—")),
            ("Category", m.get("meeting_type", "—")),
            ("Sentiment", m.get("sentiment", "Neutral")),
            ("Engine", m.get("ai_source", "—")),
        ]):
            c = strip.rows[0].cells[i]
            _shade(c, VIOLET_SOFT_HEX)
            _margins(c, 70, 70, 95, 95)
            p = c.paragraphs[0]
            rk = p.add_run(f"{k}: ")
            rk.bold = True
            rk.font.size = Pt(8.5)
            p.add_run(str(v)).font.size = Pt(8.5)

        _heading(doc, "Executive Summary")
        sp = doc.add_paragraph(m.get("summary", ""))
        sp.paragraph_format.line_spacing = 1.25
        for r in sp.runs:
            r.font.size = Pt(9.5)

        kps = m.get("key_points") or []
        if kps:
            _heading(doc, "Key Discussion Points")
            for kp in kps:
                bp = doc.add_paragraph(style="List Bullet")
                bp.add_run(str(kp)).font.size = Pt(9.5)

        _docx_tasks(doc, payload.get("action_items") or [])

        doc.add_paragraph().paragraph_format.space_before = Pt(18)
        sig = doc.add_table(rows=2, cols=2)
        sig.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, lbl in enumerate(["PREPARED BY (HR)", "REVIEWED / APPROVED BY"]):
            r0 = sig.rows[0].cells[i].paragraphs[0].add_run(lbl)
            r0.bold = True
            r0.font.size = Pt(8)
            r0.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
            sig.rows[1].cells[i].paragraphs[0].add_run("\n_______________________________\nSignature & Date").font.size = Pt(8.5)
    else:
        metrics = payload.get("metrics", {})
        doc.add_paragraph().paragraph_format.space_after = Pt(2)
        kpi = doc.add_table(rows=1, cols=5)
        kpi.alignment = WD_TABLE_ALIGNMENT.CENTER
        _borders(kpi, color="DDD6FE", sz="4")
        for i, (lbl, val) in enumerate([
            ("MEETINGS", metrics.get("total_meetings", 0)),
            ("TOTAL TASKS", metrics.get("total_tasks", 0)),
            ("COMPLETED", metrics.get("completed_tasks", 0)),
            ("PENDING", metrics.get("pending_tasks", 0)),
            ("OVERDUE", metrics.get("overdue_tasks", 0)),
        ]):
            c = kpi.rows[0].cells[i]
            _shade(c, VIOLET_SOFT_HEX)
            _margins(c, 85, 85, 50, 50)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            rv = p.add_run(f"{val}\n")
            rv.bold = True
            rv.font.size = Pt(14)
            rl = p.add_run(lbl)
            rl.font.size = Pt(7.5)
            rl.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

        _heading(doc, "Interaction History")
        meetings = payload.get("meetings") or []
        if not meetings:
            doc.add_paragraph("No meetings recorded for this employee yet.")
        else:
            for idx, m in enumerate(meetings, 1):
                mp = doc.add_paragraph()
                mp.paragraph_format.space_before = Pt(6)
                rt = mp.add_run(f"{idx}. {m.get('title', 'Meeting')}  ")
                rt.bold = True
                rt.font.size = Pt(10)
                rd = mp.add_run(f"({m.get('meeting_date', '')} • {m.get('meeting_type', '')})")
                rd.font.size = Pt(8.5)
                rd.font.color.rgb = RGBColor(0x6D, 0x28, 0xD9)
                doc.add_paragraph(m.get("summary", "")).runs[0].font.size = Pt(9.2)

        _docx_tasks(doc, payload.get("action_items") or [])

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
