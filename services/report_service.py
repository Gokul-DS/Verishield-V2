"""Render the same structured report used by the HTML preview, entirely in memory."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle,
)

from services.report_data import build_report, mask_doc_number  # re-export for older callers

INK = "#142F33"
GREEN = "#07594D"
MUTED = "#435D64"
RULE = "#D1DFDE"


def style(name, size, *, color=INK, bold=False, **kwargs):
    return ParagraphStyle(
        name, fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size, leading=size * 1.32, textColor=colors.HexColor(color), **kwargs,
    )


def safe(value):
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return escape(text).replace("\n", "<br/>")


def render_pdf(report):
    if report.needs_browser_fonts:
        raise ValueError("Use browser printing for characters outside the built-in PDF font.")
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=64, bottomMargin=54,
        title=f"VeriShield {report.title} {report.case}", author="VeriShield",
    )
    body = style("Body", 9.5)
    label = style("Field", 9.5, bold=True)
    column = style("Column", 8.5, bold=True, color=GREEN)
    section_title = style("Section", 12, bold=True, spaceBefore=12, spaceAfter=6, keepWithNext=True)
    note = style("Note", 9, color=MUTED, spaceAfter=5)
    title = style("Title", 22, bold=True, spaceAfter=4)
    status = style("Status", 11, bold=True, color=GREEN, spaceBefore=8, spaceAfter=5)
    width = document.width - 12

    def page_marks(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(GREEN))
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawString(42, h - 38, "VERISHIELD")
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(w - 42, h - 38, f"{report.source}   /   Case {report.case}")
        canvas.setStrokeColor(colors.HexColor(RULE))
        canvas.line(42, h - 49, w - 42, h - 49)
        canvas.line(42, 42, w - 42, 42)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.setFont("Helvetica", 8.5)
        canvas.drawString(42, 27, "PRELIMINARY   /   For human review")
        canvas.drawRightString(w - 42, 27, f"{report.title}   /   Page {doc.page}")
        canvas.restoreState()

    content = [
        Paragraph(safe(report.title), title),
        Paragraph(f"Generated {safe(report.generated)}", note),
        Paragraph(f"{safe(report.status)} &nbsp; | &nbsp; {safe(report.assessment)}", status),
        Paragraph(safe(report.description), body),
    ]
    for section in report.sections:
        content.append(Paragraph(safe(section.title), section_title))
        if not section.rows:
            content.append(Paragraph("No results recorded.", note))
            continue
        pairs = len(section.columns) == 2
        rows = [] if pairs else [[Paragraph(safe(cell), column) for cell in section.columns]]
        for row in section.rows:
            rows.append([Paragraph(safe(value), label if index == 0 else body)
                         for index, value in enumerate(row)])
        table = LongTable(rows, colWidths=[width * share for share in section.widths],
                          repeatRows=0 if pairs else 1, splitInRow=1, hAlign="LEFT")
        rules = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor(RULE)),
        ]
        rules.append(("BACKGROUND", (0, 0), (0, -1) if pairs else (-1, 0),
                      colors.HexColor("#EAF4F1")))
        table.setStyle(TableStyle(rules))
        content.append(table)
    if report.notes is not None:
        content.append(Paragraph("Reviewer notes", section_title))
        # Split long notes across pages instead of placing them in an unbreakable cell.
        for line in report.notes.splitlines():
            content.append(Paragraph(safe(line), body) if line.strip() else Spacer(1, body.leading))
    content.extend([Spacer(1, 14), Paragraph(safe(report.notice), note)])
    document.build(content, onFirstPage=page_marks, onLaterPages=page_marks)
    return output.getvalue()


def generate_pdf_report(screening, document, user=None):
    """Maintain the existing return type. The exporter never supplies reviewer identity."""
    return None, render_pdf(build_report(screening, document))
