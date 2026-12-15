from __future__ import annotations

from io import BytesIO
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_sbar_pdf_bytes(report: Dict[str, Any]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CardioTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F2942"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "CardioH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0D9488"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "CardioBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    disclaimer_style = ParagraphStyle(
        "CardioDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#991B1B"),
        backColor=colors.HexColor("#FEF2F2"),
        borderPadding=6,
    )

    story = []
    story.append(Paragraph("CardioPal — Clinical Event SBAR Report (Simulation Only)", title_style))
    story.append(Paragraph(report.get("disclaimer", "SIMULATION-ONLY AI REPORT"), disclaimer_style))
    story.append(Spacer(1, 10))

    meta_data = [
        ["Report ID", str(report.get("report_id", "")), "Event ID", str(report.get("event_id", ""))],
        ["Patient ID", str(report.get("patient_id", "")), "Review Status", str(report.get("review_status", ""))],
    ]
    meta_table = Table(meta_data, colWidths=[1.1 * inch, 2.3 * inch, 1.2 * inch, 2.3 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Executive Summary", h2_style))
    story.append(Paragraph(str(report.get("concise_summary", "")), body_style))

    sit = report.get("situation") or {}
    story.append(Paragraph("S — Situation", h2_style))
    story.append(
        Paragraph(
            f"Patient: {sit.get('patient_label', 'N/A')} | Classification: {sit.get('event_classification', 'N/A')} | "
            f"Priority: {sit.get('assigned_priority', 'N/A')} | Received: {sit.get('received_at', 'N/A')}",
            body_style,
        )
    )

    bg = report.get("background") or {}
    story.append(Paragraph("B — Background", h2_style))
    comorb = ", ".join(bg.get("comorbidities") or []) or "None documented"
    meds = ", ".join(
        f"{m.get('medication_name')} {m.get('dosage_display', '')}" for m in (bg.get("current_medications") or [])
    ) or "None documented"
    story.append(Paragraph(f"<b>Primary Condition:</b> {bg.get('primary_condition', 'N/A')}", body_style))
    story.append(Paragraph(f"<b>Comorbidities:</b> {comorb}", body_style))
    story.append(Paragraph(f"<b>Medications:</b> {meds}", body_style))
    story.append(Paragraph(f"<b>Prior ECG:</b> {bg.get('previous_ecg', 'Unavailable')}", body_style))

    assess = report.get("assessment") or {}
    story.append(Paragraph("A — Assessment & Validation", h2_style))
    story.append(
        Paragraph(
            f"<b>Validation Status:</b> {assess.get('validation_status', 'N/A')} | "
            f"<b>Signal Quality:</b> {assess.get('signal_quality', 'N/A')}",
            body_style,
        )
    )
    for obs in assess.get("telemetry_observations") or []:
        story.append(Paragraph(f"• {obs}", body_style))
    for gap in assess.get("data_gaps") or []:
        story.append(Paragraph(f"• [Data Gap] {gap}", body_style))

    rec = report.get("recommendation") or {}
    story.append(Paragraph("R — Review Items (Non-Prescriptive)", h2_style))
    for item in rec.get("items_requiring_clinical_review") or []:
        story.append(Paragraph(f"• {item}", body_style))
    story.append(Paragraph(f"<i>{rec.get('non_prescriptive_notice', '')}</i>", body_style))

    refs = report.get("source_references") or []
    if refs:
        story.append(Paragraph("Source References", h2_style))
        for ref in refs:
            story.append(
                Paragraph(
                    f"• [{ref.get('ref_code')}] {ref.get('title')} ({ref.get('source_organization')}, {ref.get('publication_date')})",
                    body_style,
                )
            )

    doc.build(story)
    return buffer.getvalue()
