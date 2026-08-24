"""
reports.py
----------
Report generation: Excel (openpyxl-styled), CSV, and PDF (reportlab) exports
for the Reports page, plus the downloadable historical-data Excel template
with a DATA_DICTIONARY sheet, and full database export.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Optional

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

import analytics
import config
import models

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
TITLE_FONT = Font(bold=True, size=14, color="1F4E78")
SUBTITLE_FONT = Font(italic=True, size=10, color="595959")
THIN_BORDER = Border(*[Side(style="thin", color="D9D9D9")] * 4)


# --------------------------------------------------------------------------
# Generic styled Excel writer
# --------------------------------------------------------------------------
def _style_header(ws: Worksheet, row: int, n_cols: int) -> None:
    for c in range(1, n_cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def _autofit(ws: Worksheet, df: pd.DataFrame, start_col: int = 1) -> None:
    for i, col in enumerate(df.columns, start=start_col):
        max_len = max([len(str(col))] + [len(str(v)) for v in df[col].astype(str).tolist()[:200]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(max_len + 3, 10), 45)


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Report", title: Optional[str] = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    start_row = 1
    if title:
        ws.cell(row=1, column=1, value=title).font = TITLE_FONT
        ws.cell(row=2, column=1, value=f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}").font = SUBTITLE_FONT
        start_row = 4

    for j, col_name in enumerate(df.columns, start=1):
        ws.cell(row=start_row, column=j, value=str(col_name))
    _style_header(ws, start_row, len(df.columns))

    for i, (_, row) in enumerate(df.iterrows(), start=start_row + 1):
        for j, val in enumerate(row, start=1):
            cell = ws.cell(row=i, column=j, value=val if pd.notna(val) else None)
            cell.border = THIN_BORDER

    _autofit(ws, df)
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


# --------------------------------------------------------------------------
# PDF export (reportlab)
# --------------------------------------------------------------------------
def dataframe_to_pdf_bytes(df: pd.DataFrame, title: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                     TableStyle)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=1.2 * cm, bottomMargin=1.2 * cm)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles["Title"]),
        Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]),
        Spacer(1, 12),
    ]

    df_display = df.fillna("").astype(str)
    data = [list(df_display.columns)] + df_display.values.tolist()

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D9D9D9")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F2F2")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()


# --------------------------------------------------------------------------
# Report type builders (used by the Reports page)
# --------------------------------------------------------------------------
def build_report(df: pd.DataFrame, report_type: str, **kwargs) -> pd.DataFrame:
    """Return a DataFrame for the requested report_type. Mirrors analytics.py functions."""
    if report_type == "Monthly":
        year = kwargs.get("year")
        return analytics.monthly_complaints(df, year=year)
    if report_type == "Quarterly":
        return analytics.quarterly_complaints(df)
    if report_type == "Annual":
        return analytics.year_on_year_comparison(df)
    if report_type == "Customer":
        return analytics.complaints_by_customer(df)
    if report_type == "Product":
        return analytics.complaints_by_product(df, top_n=None)
    if report_type == "Complaint Category":
        return analytics.pareto_analysis(df)
    if report_type == "Root Cause":
        return analytics.root_cause_distribution(df)
    if report_type == "Open Complaints":
        return df[~df["status"].isin(config.CLOSED_STATUSES)][models.COMPLAINT_FIELDS] if not df.empty else df
    if report_type == "Overdue Complaints":
        return analytics.overdue_complaints(df)
    if report_type == "CAPA Status":
        cols = ["complaint_id", "customer", "product", "root_cause_category",
                "corrective_action", "preventive_action", "responsible_department",
                "responsible_person", "target_date", "status"]
        return df[cols] if not df.empty else df
    raise ValueError(f"Unknown report type: {report_type}")


# --------------------------------------------------------------------------
# Excel import template (with DATA_DICTIONARY sheet)
# --------------------------------------------------------------------------
FIELD_DESCRIPTIONS = {
    "complaint_date": "Date the complaint occurred / was raised by the customer (YYYY-MM-DD).",
    "received_date": "Date the complaint was received by the company (YYYY-MM-DD).",
    "customer": "Customer / client name (required).",
    "customer_code": "Internal customer code, if available.",
    "product": "Product name (required).",
    "product_category": "Product category, e.g. Whole Chicken, Chicken Parts.",
    "production_date": "Date the affected batch was produced.",
    "batch_number": "Production batch / lot number.",
    "expiry_date": "Product expiry date.",
    "complaint_type": "High-level complaint type, e.g. Product Quality, Service.",
    "complaint_category": "Specific category, e.g. Foreign Material, Weight, Temperature.",
    "complaint_description": "Free-text description of the complaint (required).",
    "quantity_complained": "Quantity the customer complained about (numeric).",
    "quantity_affected": "Quantity actually confirmed affected (numeric).",
    "severity": "Low / Medium / High / Critical.",
    "source": "How the complaint was received, e.g. Customer Call, Email.",
    "country": "Country of the customer.",
    "plant": "Producing plant / facility.",
    "investigation_status": "Current investigation workflow stage.",
    "root_cause": "Free-text root cause description.",
    "root_cause_category": "Root cause category, e.g. Process, Raw Material, Equipment.",
    "immediate_action": "Immediate containment action taken.",
    "corrective_action": "Corrective action to fix the root cause.",
    "preventive_action": "Preventive action to stop recurrence.",
    "responsible_department": "Department responsible for closing the complaint.",
    "responsible_person": "Person responsible for closing the complaint.",
    "target_date": "Target date for closing the complaint.",
    "closure_date": "Date the complaint was actually closed.",
    "status": "Complaint status (New, Under Investigation, ... Closed).",
    "verification_status": "Effectiveness verification result of the CAPA.",
    "customer_response": "Customer's response / feedback after resolution.",
    "final_disposition": "Final disposition, e.g. Credit Note Issued, Replacement Sent.",
    "remarks": "Any additional remarks / notes.",
}


def build_excel_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "COMPLAINTS_DATA"

    columns = models.COMPLAINT_FIELDS
    for j, col in enumerate(columns, start=1):
        ws.cell(row=1, column=j, value=col)
    _style_header(ws, 1, len(columns))
    for j, _ in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = 22
    ws.freeze_panes = "A2"

    # Sample row (illustrative, clearly marked, not real data)
    sample = {
        "complaint_date": "2026-01-15", "received_date": "2026-01-16",
        "customer": "SAMPLE CUSTOMER LTD", "customer_code": "CUST-001",
        "product": "Whole Chicken 1kg", "product_category": "Whole Chicken",
        "production_date": "2026-01-10", "batch_number": "B20260110-2",
        "expiry_date": "2026-01-24", "complaint_type": "Product Quality",
        "complaint_category": "Foreign Material", "complaint_description": "Example: plastic fragment found in package",
        "quantity_complained": 5, "quantity_affected": 2, "severity": "High",
        "source": "Customer Call", "country": "Egypt", "plant": "Plant 1",
        "investigation_status": "Not Started", "root_cause": "", "root_cause_category": "",
        "immediate_action": "", "corrective_action": "", "preventive_action": "",
        "responsible_department": "Quality Assurance", "responsible_person": "",
        "target_date": "2026-01-25", "closure_date": "", "status": "New",
        "verification_status": "", "customer_response": "", "final_disposition": "", "remarks": "",
    }
    for j, col in enumerate(columns, start=1):
        ws.cell(row=2, column=j, value=sample.get(col, ""))

    # Data dictionary sheet
    dd = wb.create_sheet("DATA_DICTIONARY")
    dd.cell(row=1, column=1, value="Field Name")
    dd.cell(row=1, column=2, value="Description")
    dd.cell(row=1, column=3, value="Example / Allowed Values")
    _style_header(dd, 1, 3)
    dd.column_dimensions["A"].width = 26
    dd.column_dimensions["B"].width = 70
    dd.column_dimensions["C"].width = 40

    examples = {
        "severity": ", ".join(config.DEFAULT_SEVERITIES),
        "status": ", ".join(config.DEFAULT_STATUSES),
        "complaint_category": ", ".join(config.DEFAULT_COMPLAINT_CATEGORIES),
        "root_cause_category": ", ".join(config.DEFAULT_ROOT_CAUSE_CATEGORIES),
    }
    for i, col in enumerate(columns, start=2):
        dd.cell(row=i, column=1, value=col)
        dd.cell(row=i, column=2, value=FIELD_DESCRIPTIONS.get(col, ""))
        dd.cell(row=i, column=3, value=examples.get(col, ""))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
