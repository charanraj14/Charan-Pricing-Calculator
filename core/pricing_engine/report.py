from pathlib import Path
from typing import List, Dict, Any
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.lib.units import mm
from utils.formatters import format_currency
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)


def generate_batch_pdf(results: List[Dict[str, Any]], output_path: str, title="Pricing Verification Report"):
    """
    Creates a human-readable verification PDF from batch pricing results.
    Each file becomes one row and each calculation gets a detailed breakdown.
    """
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output),
        pagesize=landscape(A4),
        rightMargin=10 * mm,
        leftMargin=10 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=18,
        leading=22,
        spaceAfter=8,
    )
    small = ParagraphStyle(
        "Small",
        parent=styles["BodyText"],
        fontSize=7.5,
        leading=9,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=10,
    )
    total_style = ParagraphStyle(
        "Total",
        parent=body,
        fontSize=9,
        leading=11,
        alignment=TA_RIGHT,
    )

    story = [
        Paragraph(title, title_style),
        Paragraph(f"Total files processed: <b>{len(results)}</b>", body),
        Spacer(1, 5 * mm),
    ]

    # Summary table
    summary_data = [[
        Paragraph("<b>#</b>", small),
        Paragraph("<b>Customer / Folder</b>", small),
        Paragraph("<b>File</b>", small),
        Paragraph("<b>Qty</b>", small),
        Paragraph("<b>Material</b>", small),
        Paragraph("<b>Mode</b>", small),
        Paragraph("<b>Material Cost</b>", small),
        Paragraph("<b>Operations</b>", small),
        Paragraph("<b>Total</b>", small),
        Paragraph("<b>Status</b>", small),
    ]]

    grand_total = 0.0

    for i, item in enumerate(results, 1):
        c = item["calculation"]
        grand_total += c.total

        operation_lines = []
        for line in c.lines:
            if line.kind == "operation":
                operation_lines.append(
                    f"{line.keyword}: {line.multiplier:g} x {line.rate:g} = {line.cost:g}"
                )

        status = "OK" if not c.warnings else "WARNING"
        summary_data.append([
            Paragraph(str(i), small),
            Paragraph(item["customer"], small),
            Paragraph(item["file_name"], small),
            Paragraph(f"{c.quantity:g}", small),
            Paragraph(c.material or "NOT FOUND", small),
            Paragraph(c.pricing_mode, small),
            Paragraph(format_currency(c.material_cost), small),
            Paragraph("<br/>".join(operation_lines) or "-", small),
            Paragraph(f"<b>{format_currency(c.total)}</b>", small),
            Paragraph(status, small),
        ])

    table = Table(
        summary_data,
        colWidths=[8*mm, 35*mm, 65*mm, 15*mm, 22*mm, 18*mm, 25*mm, 65*mm, 25*mm, 20*mm],
        repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263238")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B0B0B0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(table)

    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            f"<b>Grand Total: {format_currency(grand_total)}</b>",
            ParagraphStyle("Grand", parent=body, fontSize=12, alignment=TA_RIGHT)
        )
    )

    # Detailed pages: useful for verifying individual calculations.
    if results:
        story.append(PageBreak())
        story.append(Paragraph("Detailed Calculation Breakdown", title_style))

    for i, item in enumerate(results, 1):
        c = item["calculation"]

        story.append(Paragraph(
            f"<b>{i}. {item['customer']} — {item['file_name']}</b>",
            body
        ))
        story.append(Paragraph(
            f"Pricing text: <font name='Courier'>{item['job_text']}</font>",
            small
        ))
        story.append(Paragraph(
            f"Quantity: <b>{c.quantity:g}</b> &nbsp;&nbsp; "
            f"Material: <b>{c.material or 'NOT FOUND'}</b> &nbsp;&nbsp; "
            f"Mode: <b>{c.pricing_mode}</b>",
            small
        ))

        detail_data = [[
            Paragraph("<b>Type</b>", small),
            Paragraph("<b>Keyword</b>", small),
            Paragraph("<b>Rate</b>", small),
            Paragraph("<b>Multiplier</b>", small),
            Paragraph("<b>Cost</b>", small),
            Paragraph("<b>Calculation / Rule</b>", small),
        ]]

        for line in c.lines:
            detail_data.append([
                Paragraph(line.kind.title(), small),
                Paragraph(line.keyword, small),
                Paragraph(format_currency(line.rate), small),
                Paragraph(f"{line.multiplier:g}", small),
                Paragraph(format_currency(line.cost), small),
                Paragraph(line.pricing_note, small),
            ])

        detail = Table(
            detail_data,
            colWidths=[22*mm, 30*mm, 22*mm, 25*mm, 25*mm, 125*mm],
            repeatRows=1,
        )
        detail.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#455A64")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#BDBDBD")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(Spacer(1, 2 * mm))
        story.append(detail)

        if c.ignored_text:
            story.append(Paragraph(
                f"<b>Ignored after !:</b> {c.ignored_text}",
                small
            ))

        for warning in c.warnings:
            story.append(Paragraph(
                f"<b>WARNING:</b> {warning}",
                small
            ))

        story.append(Paragraph(
            f"<b>Total: {format_currency(c.total)}</b>",
            total_style
        ))
        story.append(Spacer(1, 5 * mm))

    # --------------------------------------------------------
    # Separate section for jobs where no material was detected
    # --------------------------------------------------------

    no_material = [
        item for item in results
        if item["calculation"].material is None
    ]

    if no_material:
        story.append(PageBreak())
        story.append(Paragraph("No Material Detected", title_style))
        story.append(Paragraph(
            f"These {len(no_material)} file(s) could not be matched "
            f"to any configured material keyword. They were not given "
            f"a material price.",
            body
        ))
        story.append(Spacer(1, 4 * mm))

        no_material_data = [[
            Paragraph("<b>#</b>", small),
            Paragraph("<b>Customer / Folder</b>", small),
            Paragraph("<b>File</b>", small),
            Paragraph("<b>Pricing Text</b>", small),
            Paragraph("<b>Quantity</b>", small),
            Paragraph("<b>Status</b>", small),
        ]]

        for i, item in enumerate(no_material, 1):
            c = item["calculation"]
            no_material_data.append([
                Paragraph(str(i), small),
                Paragraph(item["customer"], small),
                Paragraph(item["file_name"], small),
                Paragraph(item["job_text"], small),
                Paragraph(f"{c.quantity:g}", small),
                Paragraph("<b>NO MATERIAL DETECTED</b>", small),
            ])

        no_material_table = Table(
            no_material_data,
            colWidths=[
                10 * mm,
                40 * mm,
                65 * mm,
                100 * mm,
                20 * mm,
                35 * mm,
            ],
            repeatRows=1,
        )

        no_material_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263238")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B0B0B0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))

        story.append(no_material_table)

    doc.build(story)
    return str(output)
