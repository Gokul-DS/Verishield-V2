from xml.sax.saxutils import escape
from flask import current_app
import os
import io
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from config import Config


def mask_doc_number(doc_num):
    """Masks middle characters of document number for security/privacy."""
    if not doc_num or len(doc_num) < 4:
        return doc_num or "N/A"
    if len(doc_num) <= 6:
        return doc_num[0] + "****" + doc_num[-1]
    return doc_num[:2] + ("*" * (len(doc_num) - 4)) + doc_num[-2:]


def generate_pdf_report(screening, document, user=None):
    """
    Generates an official, publication-quality PDF Preliminary Document Screening Report
    using ReportLab. Returns (filepath, in_memory_bytes).
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom ReportLab Styles
    header_title_style = ParagraphStyle(
        'HeaderTitle',
        parent=styles['Heading1'],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#0F172A'),
        fontName='Helvetica-Bold'
    )
    tagline_style = ParagraphStyle(
        'Tagline',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#64748B'),
        fontName='Helvetica-Oblique'
    )
    section_title_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1E293B'),
        fontName='Helvetica-Bold',
        spaceBefore=10,
        spaceAfter=4
    )
    body_style = ParagraphStyle(
        'BodyDark',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#334155'),
        fontName='Helvetica'
    )
    body_bold = ParagraphStyle(
        'BodyBold',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#0F172A'),
        fontName='Helvetica-Bold'
    )
    disclaimer_style = ParagraphStyle(
        'DisclaimerText',
        parent=styles['Normal'],
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor('#64748B'),
        fontName='Helvetica-Oblique'
    )

    elements = []

    # =========================================================================
    # 1. HEADER & META TABLE
    # =========================================================================
    header_data = [
        [
            Paragraph("<b>VERISHIELD</b><br/><font size=8 color='#64748B'>AI-Based Fake Identity & Document Screening System</font>", header_title_style),
            Paragraph(f"<b>SCREENING REPORT</b><br/>ID: #{screening.id:06d}<br/>Date: {screening.created_at.strftime('%Y-%m-%d %H:%M UTC') if screening.created_at else 'Recent'}", ParagraphStyle('RightH', parent=body_style, alignment=2))
        ]
    ]
    t_header = Table(header_data, colWidths=[3.8 * inch, 3.8 * inch])
    t_header.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
    ]))
    elements.append(t_header)
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#2563EB'), spaceAfter=8, spaceBefore=4))

    # =========================================================================
    # 2. RISK SCORE BANNER
    # =========================================================================
    risk_color = colors.HexColor('#16A34A') if screening.risk_level == 'LOW' else (
        colors.HexColor('#D97706') if screening.risk_level in ('MEDIUM', 'UNRATED') else colors.HexColor('#DC2626')
    )
    risk_bg = colors.HexColor('#F0FDF4') if screening.risk_level == 'LOW' else (
        colors.HexColor('#FFFBEB') if screening.risk_level in ('MEDIUM', 'UNRATED') else colors.HexColor('#FEF2F2')
    )

    heading = ("UNRATED — Manual verification required" if screening.reported_score is None else
               f"PRELIMINARY RISK SCORE: {screening.risk_score} / 100 ({screening.risk_level} RISK)")
    risk_data = [
        [
            Paragraph(f"<font size=11><b>{heading}</b></font><br/><font size=8>{screening.recommendation}</font>", ParagraphStyle('RiskText', parent=body_style, textColor=risk_color))
        ]
    ]
    t_risk = Table(risk_data, colWidths=[7.6 * inch])
    t_risk.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), risk_bg),
        ('BOX', (0, 0), (-1, -1), 1, risk_color),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(t_risk)
    elements.append(Spacer(1, 8))

    # =========================================================================
    # 3. DOCUMENT & CANDIDATE PROFILE
    # =========================================================================
    elements.append(Paragraph("1. Document & Identity Overview", section_title_style))
    profile_data = [
        [Paragraph("<b>Full Name:</b>", body_style), Paragraph(escape(screening.full_name or 'N/A'), body_bold),
         Paragraph("<b>Document Type:</b>", body_style), Paragraph(escape(screening.document_type or 'N/A'), body_bold)],
        [Paragraph("<b>Masked Number:</b>", body_style), Paragraph(escape(mask_doc_number(screening.document_number)), body_bold),
         Paragraph("<b>Nationality:</b>", body_style), Paragraph(escape(screening.nationality or 'N/A'), body_bold)],
        [Paragraph("<b>Date of Birth:</b>", body_style), Paragraph(escape(screening.dob or 'N/A'), body_bold),
         Paragraph("<b>Expiry Date:</b>", body_style), Paragraph(escape(screening.expiry_date or 'N/A'), body_bold)],
        [Paragraph("<b>File SHA-256:</b>", body_style), Paragraph(f"<font size=7>{document.file_hash[:20]}...</font>" if document else 'N/A', body_style),
         Paragraph("<b>Review Status:</b>", body_style), Paragraph(f"<b>{screening.status}</b>", body_bold)],
    ]
    t_profile = Table(profile_data, colWidths=[1.4 * inch, 2.4 * inch, 1.4 * inch, 2.4 * inch])
    t_profile.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t_profile)
    elements.append(Spacer(1, 8))

    # =========================================================================
    # 4. DOCUMENT VALIDATION & CONSISTENCY TABLE
    # =========================================================================
    elements.append(Paragraph("2. Document Validation Checks", section_title_style))
    val_table_data = [[Paragraph("<b>Check Name</b>", body_bold), Paragraph("<b>Category</b>", body_bold), Paragraph("<b>Status</b>", body_bold), Paragraph("<b>Details</b>", body_bold)]]
    for v in screening.validation_results:
        st_color = '#16A34A' if v.status == 'PASS' else ('#D97706' if v.status == 'WARN' else '#DC2626')
        val_table_data.append([
            Paragraph(v.check_name, body_style),
            Paragraph(v.category, body_style),
            Paragraph(f"<font color='{st_color}'><b>{v.status}</b></font>", body_style),
            Paragraph(escape(v.message), body_style)
        ])
    t_val = Table(val_table_data, colWidths=[2.0 * inch, 1.3 * inch, 0.9 * inch, 3.4 * inch])
    t_val.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(t_val)
    elements.append(Spacer(1, 8))

    # =========================================================================
    # 5. COMPUTER VISION FORENSICS TABLE
    # =========================================================================
    elements.append(Paragraph("3. Computer Vision Forensic Analysis", section_title_style))
    forensic_table_data = [[Paragraph("<b>Forensic Indicator</b>", body_bold), Paragraph("<b>Status</b>", body_bold), Paragraph("<b>Impact</b>", body_bold), Paragraph("<b>Evaluation Finding</b>", body_bold)]]
    for f in screening.forensic_results:
        fst_color = '#16A34A' if f.status == 'PASS' else ('#2563EB' if f.status == 'INFO' else ('#D97706' if f.status == 'WARNING' else '#7C3AED'))
        forensic_table_data.append([
            Paragraph(f.check_name, body_style),
            Paragraph(f"<font color='{fst_color}'><b>{f.status}</b></font>", body_style),
            Paragraph(f"+{f.score_impact}" if f.score_impact > 0 else "0", body_style),
            Paragraph(escape(f.message), body_style)
        ])
    t_for = Table(forensic_table_data, colWidths=[2.2 * inch, 1.0 * inch, 0.7 * inch, 3.7 * inch])
    t_for.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(t_for)
    elements.append(Spacer(1, 8))

    # =========================================================================
    # 6. FACE & WATCHLIST SUMMARY
    # =========================================================================
    face_obj = screening.face_results[0] if screening.face_results else None
    face_text = f"Status: {face_obj.status} ({face_obj.similarity_score}%) — {face_obj.message}" if face_obj else "No face comparison data."
    if face_obj and face_obj.similarity_score is None:
        face_text = face_obj.message
    wl_text = "⚠ DEMO WATCHLIST MATCH DETECTED" if screening.is_watchlist_match else "✓ No matching record in Configurable Demo Watchlist."
    if not current_app.config['DEMO_MODE']:
        wl_text = "Unavailable. No external database queried."
    dup_text = "⚠ Potential duplicate record flagged in historical screenings." if screening.is_duplicate else "✓ First-time document screening (no duplicates)."

    misc_data = [
        [Paragraph("<b>Face Comparison:</b>", body_style), Paragraph(face_text, body_style)],
        [Paragraph("<b>Watchlist:</b>", body_style), Paragraph(wl_text, body_style)],
        [Paragraph("<b>Duplicate Screen:</b>", body_style), Paragraph(dup_text, body_style)],
    ]
    t_misc = Table(misc_data, colWidths=[1.8 * inch, 5.8 * inch])
    t_misc.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(t_misc)
    elements.append(Spacer(1, 8))

    # =========================================================================
    # 7. HUMAN REVIEWER NOTES & DISCLAIMER
    # =========================================================================
    review_notes = screening.reviewer_notes or "No manual reviewer notes recorded."
    reviewed_by = screening.reviewed_by or (user.username if user else "Officer Pending")
    rev_data = [
        [Paragraph(f"<b>Human Reviewer Determination:</b> {screening.status} | <b>Officer:</b> {escape(reviewed_by)}<br/><b>Notes:</b> {escape(review_notes)}", body_style)]
    ]
    t_rev = Table(rev_data, colWidths=[7.6 * inch])
    t_rev.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#EFF6FF')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#3B82F6')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_rev)
    elements.append(Spacer(1, 8))

    # Legal Disclaimer
    disclaimer_text = (
        "<b>LEGAL & OPERATIONAL DISCLAIMER:</b> VeriShield is an intelligent preliminary document screening tool engineered "
        "to assist authorized personnel by highlighting potential tampering and consistency risk indicators. It does NOT make "
        "conclusive legal fraud determinations nor does it authenticate official identity. Final verification decisions remain "
        "the strict responsibility of authorized human reviewers."
    )
    elements.append(Paragraph(disclaimer_text, disclaimer_style))

    # Build Document
    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    # Save to reports folder
    report_filename = f"report_screening_{screening.id:06d}.pdf"
    report_path = os.path.join(Config.REPORTS_FOLDER, report_filename)
    with open(report_path, 'wb') as f:
        f.write(pdf_bytes)

    return report_path, pdf_bytes
