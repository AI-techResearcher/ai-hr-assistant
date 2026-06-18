"""Generate a printable payslip PDF from a payroll computation."""
from __future__ import annotations

import os
from datetime import date

from fpdf import FPDF

from app.config import settings
from app.services.payroll_ph import PayrollResult

GENERATED_DIR = os.getenv("GENERATED_DIR", "generated")


def _peso(value: float) -> str:
    return f"PHP {value:,.2f}"


def generate_payslip_pdf(
    *,
    employee_name: str,
    employee_code: str,
    position: str,
    department: str,
    period_start: date,
    period_end: date,
    result: PayrollResult,
    out_dir: str | None = None,
) -> str:
    """Render a payslip PDF and return its file path."""
    out_dir = out_dir or GENERATED_DIR
    os.makedirs(out_dir, exist_ok=True)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Header
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, settings.app_name, ln=True)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "PAYSLIP", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Pay period: {period_start.isoformat()} to {period_end.isoformat()}", ln=True)
    pdf.ln(2)

    # Employee block
    pdf.set_font("Helvetica", "", 11)
    for label, value in [
        ("Employee", f"{employee_name} ({employee_code})"),
        ("Position", position),
        ("Department", department),
    ]:
        pdf.cell(40, 7, f"{label}:", border=0)
        pdf.cell(0, 7, value, ln=True)
    pdf.ln(3)

    def row(label: str, value: float, bold: bool = False):
        pdf.set_font("Helvetica", "B" if bold else "", 11)
        pdf.cell(120, 8, label, border="B")
        pdf.cell(0, 8, _peso(value), border="B", ln=True, align="R")

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Earnings", ln=True)
    row("Basic pay", result.basic_pay)
    row("Allowances", result.allowances)
    row("Overtime pay", result.overtime_pay)
    row("Gross pay", result.gross_pay, bold=True)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Deductions", ln=True)
    row("SSS contribution", result.sss_ee)
    row("PhilHealth contribution", result.philhealth_ee)
    row("Pag-IBIG contribution", result.pagibig_ee)
    row("Withholding tax (BIR)", result.withholding_tax)
    row("Other deductions", result.other_deductions)
    row("Total deductions", result.total_deductions, bold=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(120, 10, "NET PAY", border="T")
    pdf.cell(0, 10, _peso(result.net_pay), border="T", ln=True, align="R")

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(
        0,
        4,
        "This payslip was generated automatically by the Autonomous HR Assistant. "
        "Statutory contributions use representative recent schedules; verify against "
        "the latest SSS/PhilHealth/HDMF/BIR circulars before official use.",
    )

    safe_code = employee_code.replace("/", "-")
    filename = f"payslip_{safe_code}_{period_start.isoformat()}.pdf"
    path = os.path.join(out_dir, filename)
    pdf.output(path)
    return path
