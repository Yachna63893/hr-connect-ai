"""Export generators for Monthly Briefings: 10-Slide PPTX, PDF, Word (.docx), and Calendar (.ics)."""

import html
import io
from datetime import date, datetime, timedelta
from typing import Any, Dict, List

from docx import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as PptxRGB
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches as PptxInches, Pt as PptxPt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


# Brand colors
PPT_NAVY = PptxRGB(0x0F, 0x17, 0x2A)
PPT_NAVY_MID = PptxRGB(0x1E, 0x29, 0x3B)
PPT_VIOLET = PptxRGB(0x6D, 0x28, 0xD9)
PPT_VIOLET_SOFT = PptxRGB(0xED, 0xE9, 0xFE)
PPT_WHITE = PptxRGB(0xFF, 0xFF, 0xFF)
PPT_TEXT = PptxRGB(0x1E, 0x29, 0x3B)
PPT_MUTED = PptxRGB(0x64, 0x74, 0x8B)
PPT_GREEN = PptxRGB(0x05, 0x96, 0x69)
PPT_YELLOW = PptxRGB(0xD9, 0x77, 0x06)
PPT_RED = PptxRGB(0xDC, 0x26, 0x26)


def _rag_color(rag: str) -> PptxRGB:
    if rag == "GREEN":
        return PPT_GREEN
    if rag == "YELLOW":
        return PPT_YELLOW
    if rag == "RED":
        return PPT_RED
    return PPT_MUTED


def _add_slide_header(slide, title: str, subtitle: str, slide_num: int):
    # Top navy bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0), PptxInches(0), PptxInches(13.333), PptxInches(1.1))
    bar.fill.solid()
    bar.fill.fore_color.rgb = PPT_NAVY
    bar.line.fill.background()

    # Violet accent strip
    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0), PptxInches(1.06), PptxInches(13.333), PptxInches(0.06))
    strip.fill.solid()
    strip.fill.fore_color.rgb = PPT_VIOLET
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(PptxInches(0.6), PptxInches(0.18), PptxInches(10.8), PptxInches(0.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.size = PptxPt(24)
    r.font.bold = True
    r.font.color.rgb = PPT_WHITE

    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text = subtitle
    r2.font.size = PptxPt(11)
    r2.font.color.rgb = PptxRGB(0xCB, 0xD5, 0xE1)

    # Slide number badge
    nb = slide.shapes.add_textbox(PptxInches(11.9), PptxInches(0.32), PptxInches(0.9), PptxInches(0.4))
    np = nb.text_frame.paragraphs[0]
    nr = np.add_run()
    nr.text = f"Slide {slide_num}/10"
    nr.font.size = PptxPt(10)
    nr.font.bold = True
    nr.font.color.rgb = PptxRGB(0xC4, 0xB5, 0xFD)


def _add_bullets_box(slide, left, top, width, height, items: List[str], empty_msg: str):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(left), PptxInches(top), PptxInches(width), PptxInches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = PptxRGB(0xF8, 0xFA, 0xFC)
    box.line.color.rgb = PptxRGB(0xE2, 0xE8, 0xF0)

    tb = slide.shapes.add_textbox(PptxInches(left + 0.25), PptxInches(top + 0.2), PptxInches(width - 0.5), PptxInches(height - 0.4))
    tf = tb.text_frame
    tf.word_wrap = True
    display = items[:9] if items else [empty_msg]
    for idx, text in enumerate(display):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = PptxPt(8)
        r = p.add_run()
        r.text = f"•  {text[:180]}"
        r.font.size = PptxPt(13)
        r.font.color.rgb = PPT_TEXT if items else PPT_MUTED


def generate_briefing_pptx(
    cycle: Dict[str, Any],
    overview: Dict[str, Any],
    consolidation: Dict[str, Any],
    updates: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
    action_items: List[Dict[str, Any]],
) -> bytes:
    """Generate a 10-slide executive PowerPoint deck (.pptx) from real briefing data."""
    prs = Presentation()
    prs.slide_width = PptxInches(13.333)
    prs.slide_height = PptxInches(7.5)
    blank = prs.slide_layouts[6]

    month = cycle.get("reporting_month", "")
    kpis = overview.get("kpis", {})
    facts = consolidation.get("submitted_facts", {})
    recs = consolidation.get("ai_recommendations", [])
    mom = overview.get("mom_comparison", {})
    submitted = [u for u in updates if u.get("submission_status") == "Submitted"]

    # SLIDE 1 - Title Slide
    s1 = prs.slides.add_slide(blank)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0), PptxInches(0), PptxInches(13.333), PptxInches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = PPT_NAVY
    bg.line.fill.background()

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PptxInches(0), PptxInches(6.9), PptxInches(13.333), PptxInches(0.6))
    accent.fill.solid()
    accent.fill.fore_color.rgb = PPT_VIOLET
    accent.line.fill.background()

    tb = s1.shapes.add_textbox(PptxInches(0.9), PptxInches(1.8), PptxInches(11.5), PptxInches(3.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = "HR CONNECT AI  •  EXECUTIVE BRIEFING"
    r0.font.size = PptxPt(14)
    r0.font.bold = True
    r0.font.color.rgb = PptxRGB(0xC4, 0xB5, 0xFD)

    p1 = tf.add_paragraph()
    p1.space_before = PptxPt(14)
    r1 = p1.add_run()
    r1.text = "Monthly Stakeholder Review"
    r1.font.size = PptxPt(42)
    r1.font.bold = True
    r1.font.color.rgb = PPT_WHITE

    p2 = tf.add_paragraph()
    p2.space_before = PptxPt(10)
    r2 = p2.add_run()
    r2.text = f"Reporting Period: {month}   |   {cycle.get('title', '')}"
    r2.font.size = PptxPt(18)
    r2.font.color.rgb = PptxRGB(0xCB, 0xD5, 0xE1)

    p3 = tf.add_paragraph()
    p3.space_before = PptxPt(24)
    r3 = p3.add_run()
    r3.text = f"Generated: {date.today().isoformat()}   |   Exception-Based Governance Deck"
    r3.font.size = PptxPt(12)
    r3.font.color.rgb = PptxRGB(0x94, 0xA3, 0xB8)

    # SLIDE 2 - Executive Summary
    s2 = prs.slides.add_slide(blank)
    _add_slide_header(s2, "Executive Summary", f"Consolidated Facts & AI Recommendations — {month}", 2)
    _add_bullets_box(
        s2, 0.6, 1.45, 7.3, 5.4,
        [facts.get("executive_summary", "No consolidation generated yet.")] + (facts.get("unresolved_issues") or [])[:4],
        "Run AI Consolidation to populate executive summary.",
    )
    # Right panel: AI Recommendations
    rec_box = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(8.15), PptxInches(1.45), PptxInches(4.6), PptxInches(5.4))
    rec_box.fill.solid()
    rec_box.fill.fore_color.rgb = PPT_VIOLET_SOFT
    rec_box.line.color.rgb = PPT_VIOLET
    rtb = s2.shapes.add_textbox(PptxInches(8.4), PptxInches(1.65), PptxInches(4.1), PptxInches(5.0))
    rtf = rtb.text_frame
    rtf.word_wrap = True
    rp0 = rtf.paragraphs[0]
    rr0 = rp0.add_run()
    rr0.text = "AI Advisory Recommendations"
    rr0.font.size = PptxPt(15)
    rr0.font.bold = True
    rr0.font.color.rgb = PPT_VIOLET
    for rec in (recs[:5] if recs else ["No advisory recommendations generated."]):
        rp = rtf.add_paragraph()
        rp.space_before = PptxPt(8)
        rr = rp.add_run()
        rr.text = f"→ {rec[:150]}"
        rr.font.size = PptxPt(12)
        rr.font.color.rgb = PPT_TEXT

    # SLIDE 3 - Overall KPI Dashboard + Native Bar Chart
    s3 = prs.slides.add_slide(blank)
    _add_slide_header(s3, "Overall KPI Dashboard", f"Live Operational Metrics — {month}", 3)
    cards = [
        ("Stakeholders", str(kpis.get("total_stakeholders", 0)), PPT_NAVY),
        ("Submitted", f"{kpis.get('departments_submitted', 0)}", PPT_GREEN),
        ("Pending", str(kpis.get("pending_submissions", 0)), PPT_YELLOW),
        ("Avg Target", f"{kpis.get('overall_target_achievement') or 'N/A'}%", PPT_VIOLET),
        ("Blockers", str(kpis.get("critical_blockers", 0)), PPT_RED),
        ("Prev Unresolved", str(kpis.get("previous_unresolved", 0)), PPT_NAVY_MID),
    ]
    for idx, (lbl, val, col) in enumerate(cards):
        left = 0.6 + idx * 2.05
        c = s3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PptxInches(left), PptxInches(1.4), PptxInches(1.9), PptxInches(1.45))
        c.fill.solid()
        c.fill.fore_color.rgb = PptxRGB(0xF8, 0xFA, 0xFC)
        c.line.color.rgb = col
        tb = s3.shapes.add_textbox(PptxInches(left + 0.12), PptxInches(1.55), PptxInches(1.66), PptxInches(1.1))
        tf = tb.text_frame
        tf.word_wrap = True
        p_v = tf.paragraphs[0]
        r_v = p_v.add_run()
        r_v.text = val
        r_v.font.size = PptxPt(26)
        r_v.font.bold = True
        r_v.font.color.rgb = col
        p_l = tf.add_paragraph()
        r_l = p_l.add_run()
        r_l.text = lbl
        r_l.font.size = PptxPt(11)
        r_l.font.color.rgb = PPT_MUTED

    # Native chart of numeric department achievement
    chart_depts = [u for u in submitted if u.get("achievement_pct") is not None]
    if chart_depts:
        cdata = CategoryChartData()
        cdata.categories = [u["department"] for u in chart_depts]
        cdata.add_series("Achievement %", tuple(u["achievement_pct"] for u in chart_depts))
        chart = s3.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED, PptxInches(0.6), PptxInches(3.1), PptxInches(12.1), PptxInches(3.9), cdata
        ).chart
        chart.has_legend = False
        chart.value_axis.maximum_scale = 120

    # SLIDE 4 - Department-wise Performance (RAG Table)
    s4 = prs.slides.add_slide(blank)
    _add_slide_header(s4, "Department-wise Performance", "Exception-Based Classification (GREEN >= 90%, YELLOW 70-89%, RED < 70% / Blocker)", 4)
    rows_cnt = max(2, min(len(updates) + 1, 10))
    tbl = s4.shapes.add_table(rows_cnt, 5, PptxInches(0.6), PptxInches(1.45), PptxInches(12.1), PptxInches(5.4)).table
    headers = ["Department", "Stakeholder", "Status", "Achievement", "Meeting Priority"]
    for c_idx, h in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = PPT_NAVY
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = h
        r.font.size = PptxPt(11)
        r.font.bold = True
        r.font.color.rgb = PPT_WHITE

    for r_idx, u in enumerate(updates[: rows_cnt - 1], start=1):
        rag = u.get("effective_rag", "UNCLASSIFIED")
        ach = f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else (u.get("target_note") or "Pending")
        vals = [u.get("department", ""), u.get("stakeholder_name", ""), rag, ach, u.get("meeting_priority", "")]
        for c_idx, val in enumerate(vals):
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PPT_WHITE if r_idx % 2 == 1 else PptxRGB(0xF8, 0xFA, 0xFC)
            p = cell.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = str(val)[:42]
            r.font.size = PptxPt(10.5)
            r.font.bold = (c_idx == 2)
            r.font.color.rgb = _rag_color(rag) if c_idx == 2 else PPT_TEXT

    # SLIDE 5 - Month-on-Month Comparison
    s5 = prs.slides.add_slide(blank)
    _add_slide_header(s5, "Month-on-Month Comparison", f"Comparing {mom.get('previous_month') or 'N/A'} vs {month}", 5)
    mom_items = []
    if not mom.get("has_previous"):
        mom_items.append("No previous month data available for comparison.")
    else:
        delta = mom.get("overall_delta")
        sign = "+" if delta is not None and delta > 0 else ""
        mom_items.append(
            f"Overall Target Achievement Change: {mom.get('previous_avg')}% -> {mom.get('current_avg')}% ({sign}{delta}%)"
            if delta is not None else "Overall numeric comparison unavailable."
        )
        for d in mom.get("department_trends", [])[:6]:
            d_str = f"{d['delta']:+.1f}%" if d.get("delta") is not None else d.get("note", "Incompatible / Missing")
            mom_items.append(f"{d['department']}: {d.get('previous_pct', 'N/A')}% -> {d.get('current_pct', 'N/A')}% ({d_str})")
    _add_bullets_box(s5, 0.6, 1.45, 12.1, 5.4, mom_items, "No comparison records available.")

    # SLIDE 6 - Key Achievements
    s6 = prs.slides.add_slide(blank)
    _add_slide_header(s6, "Key Achievements", f"Submitted Wins & Milestones — {month}", 6)
    _add_bullets_box(s6, 0.6, 1.45, 12.1, 5.4, facts.get("key_achievements") or [], "No key achievements submitted yet.")

    # SLIDE 7 - Critical Risks and Blockers
    s7 = prs.slides.add_slide(blank)
    _add_slide_header(s7, "Critical Risks & Blockers", "Submitted Challenges & Performance Gaps Requiring Escalation", 7)
    risks = (facts.get("critical_risks") or []) + (facts.get("performance_gaps") or [])
    _add_bullets_box(s7, 0.6, 1.45, 12.1, 5.4, risks, "No critical blockers reported for this cycle.")

    # SLIDE 8 - Cross-Department Dependencies
    s8 = prs.slides.add_slide(blank)
    _add_slide_header(s8, "Cross-Department Dependencies", "Inter-Department Blockers & Resolution Ownership", 8)
    dep_lines = [
        f"{d['blocked_department']} blocked by {d['responsible_department']} — {d['description']} (Owner: {d['responsible_stakeholder']}, Status: {d['status']})"
        for d in dependencies
    ]
    _add_bullets_box(s8, 0.6, 1.45, 12.1, 5.4, dep_lines, "No cross-department dependencies logged.")

    # SLIDE 9 - Pending Management Decisions
    s9 = prs.slides.add_slide(blank)
    _add_slide_header(s9, "Pending Management Decisions", "Approvals & Resource Requests Submitted by Stakeholders", 9)
    dec_lines = [
        f"[{u['department']}] {u['decisions_required']}"
        for u in submitted if (u.get("decisions_required") or "").strip()
    ]
    _add_bullets_box(s9, 0.6, 1.45, 12.1, 5.4, dec_lines, "No pending management decisions submitted.")

    # SLIDE 10 - Next Month's Action Plan
    s10 = prs.slides.add_slide(blank)
    _add_slide_header(s10, "Next Month's Action Plan", "Approved Commitments, Owners & Next-Cycle Goals", 10)
    plan_lines = [
        f"[{a['department']}] {a['title']} — Owner: {a['owner_name']} (Due: {a.get('due_date') or 'TBD'}, {a['status']})"
        for a in action_items[:6]
    ] + (facts.get("next_month_priorities") or [])[:4]
    _add_bullets_box(s10, 0.6, 1.45, 12.1, 5.4, plan_lines, "Approve post-meeting actions or submit next month goals to populate.")

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def generate_briefing_pdf(
    cycle: Dict[str, Any],
    overview: Dict[str, Any],
    consolidation: Dict[str, Any],
    updates: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
    action_items: List[Dict[str, Any]],
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=1.4*cm, bottomMargin=1.6*cm)
    styles = getSampleStyleSheet()
    NAVY = colors.HexColor("#0F172A")
    VIOLET = colors.HexColor("#6D28D9")
    st_t = ParagraphStyle("t", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=16, textColor=colors.white)
    st_s = ParagraphStyle("s", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#CBD5E1"))
    st_h = ParagraphStyle("h", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11, textColor=NAVY, spaceBefore=12, spaceAfter=4)
    st_b = ParagraphStyle("b", parent=styles["Normal"], fontName="Helvetica", fontSize=9, leading=13)
    st_th = ParagraphStyle("th", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=colors.white)

    uw = A4[0] - 3.0 * cm
    facts = consolidation.get("submitted_facts", {})
    kpis = overview.get("kpis", {})
    story: List[Any] = []

    banner = Table([[[
        Paragraph(f"Monthly Stakeholder Briefing — {html.escape(cycle.get('reporting_month', ''))}", st_t),
        Paragraph(f"{html.escape(cycle.get('title', ''))} | Generated {date.today().isoformat()}", st_s),
    ]]], colWidths=[uw])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LINEBELOW", (0, 0), (-1, -1), 3, VIOLET),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
    ]))
    story.append(banner)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Executive Summary (Submitted Facts)", st_h))
    story.append(HRFlowable(width="100%", thickness=1, color=VIOLET, spaceAfter=4))
    story.append(Paragraph(html.escape(facts.get("executive_summary", "Consolidation pending.")), st_b))
    story.append(Paragraph(
        f"Stakeholders: {kpis.get('total_stakeholders', 0)} | Submitted: {kpis.get('departments_submitted', 0)} | "
        f"Pending: {kpis.get('pending_submissions', 0)} | Avg Target: {kpis.get('overall_target_achievement') or 'N/A'}%",
        st_b,
    ))

    story.append(Paragraph("Department Performance & Exception Classification", st_h))
    story.append(HRFlowable(width="100%", thickness=1, color=VIOLET, spaceAfter=4))
    rows = [[Paragraph(h, st_th) for h in ("Department", "Status", "Achievement", "Blocker / Summary")]]
    for u in updates:
        ach = f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else (u.get("target_note") or "Pending")
        rows.append([
            Paragraph(html.escape(u.get("department", "")), st_b),
            Paragraph(html.escape(u.get("effective_rag", "")), st_b),
            Paragraph(html.escape(ach), st_b),
            Paragraph(html.escape((u.get("challenges_blockers") or u.get("actual_achievements") or "Pending submission")[:120]), st_b),
        ])
    t = Table(rows, colWidths=[uw * 0.18, uw * 0.16, uw * 0.18, uw * 0.48], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)

    if dependencies:
        story.append(Paragraph("Cross-Department Dependencies", st_h))
        story.append(HRFlowable(width="100%", thickness=1, color=VIOLET, spaceAfter=4))
        for d in dependencies:
            story.append(Paragraph(
                f"• <b>{html.escape(d['blocked_department'])}</b> ← {html.escape(d['responsible_department'])}: "
                f"{html.escape(d['description'])} ({html.escape(d['status'])})",
                st_b,
            ))

    if action_items:
        story.append(Paragraph("Action Items & Decisions", st_h))
        story.append(HRFlowable(width="100%", thickness=1, color=VIOLET, spaceAfter=4))
        for a in action_items:
            story.append(Paragraph(
                f"• [{html.escape(a['department'])}] {html.escape(a['title'])} — "
                f"Owner: {html.escape(a['owner_name'])} | Due: {html.escape(a.get('due_date') or 'Not set')} | {html.escape(a['status'])}",
                st_b,
            ))

    doc.build(story)
    return buf.getvalue()


def generate_briefing_docx(
    cycle: Dict[str, Any],
    overview: Dict[str, Any],
    consolidation: Dict[str, Any],
    updates: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
    action_items: List[Dict[str, Any]],
) -> bytes:
    doc = DocxDocument()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)

    h = doc.add_heading(f"Monthly Stakeholder Briefing — {cycle.get('reporting_month', '')}", level=1)
    h.runs[0].font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    doc.add_paragraph(f"{cycle.get('title', '')} | Generated {date.today().isoformat()}")

    facts = consolidation.get("submitted_facts", {})
    doc.add_heading("Executive Summary (Submitted Facts)", level=2)
    doc.add_paragraph(facts.get("executive_summary", "Consolidation pending."))

    recs = consolidation.get("ai_recommendations", [])
    if recs:
        doc.add_heading("AI Advisory Recommendations", level=2)
        for r in recs:
            doc.add_paragraph(r, style="List Bullet")

    doc.add_heading("Department Performance", level=2)
    tbl = doc.add_table(rows=1, cols=4)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, lbl in enumerate(["Department", "RAG Status", "Achievement", "Key Notes"]):
        tbl.rows[0].cells[i].paragraphs[0].add_run(lbl).bold = True
    for u in updates:
        row = tbl.add_row()
        ach = f"{u['achievement_pct']}%" if u.get("achievement_pct") is not None else (u.get("target_note") or "Pending")
        row.cells[0].text = u.get("department", "")
        row.cells[1].text = u.get("effective_rag", "")
        row.cells[2].text = ach
        row.cells[3].text = (u.get("challenges_blockers") or u.get("actual_achievements") or "Pending")[:140]

    if dependencies:
        doc.add_heading("Cross-Department Dependencies", level=2)
        for d in dependencies:
            doc.add_paragraph(
                f"{d['blocked_department']} blocked by {d['responsible_department']}: {d['description']} ({d['status']})",
                style="List Bullet",
            )

    if action_items:
        doc.add_heading("Action Items & Decisions", level=2)
        for a in action_items:
            doc.add_paragraph(
                f"[{a['department']}] {a['title']} — Owner: {a['owner_name']} | Due: {a.get('due_date') or 'TBD'} | {a['status']}",
                style="List Bullet",
            )

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def generate_meeting_ics(cycle: Dict[str, Any], participant_emails: List[str]) -> bytes:
    """Generate a standard RFC 5545 .ics calendar invitation."""
    dt_str = (cycle.get("meeting_datetime") or "").strip()
    try:
        start_dt = datetime.fromisoformat(dt_str)
    except ValueError:
        start_dt = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)

    end_dt = start_dt + timedelta(minutes=60)
    fmt = "%Y%m%dT%H%M%S"
    uid = f"hr-connect-briefing-{cycle.get('reporting_month', 'month')}@hrconnect.ai"
    attendees = "\r\n".join(f"ATTENDEE;CN={em}:mailto:{em}" for em in participant_emails if em)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//HR Connect AI//Monthly Stakeholder Briefing//EN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{datetime.utcnow().strftime(fmt)}Z",
        f"DTSTART:{start_dt.strftime(fmt)}",
        f"DTEND:{end_dt.strftime(fmt)}",
        f"SUMMARY:{cycle.get('title', 'Monthly Stakeholder Briefing')}",
        f"LOCATION:{cycle.get('meeting_location', 'Executive Boardroom / Zoom')}",
        "DESCRIPTION:Exception-based monthly stakeholder review generated by HR Connect AI.",
    ]
    if attendees:
        lines.append(attendees)
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")
