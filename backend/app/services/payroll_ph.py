"""Philippine payroll engine — pure, deterministic, fully unit-tested.

No LLM is involved here: payroll must be exact and reproducible. The assistant's
finance agent calls these functions so that monetary results are always computed
by real code, never "guessed" by a language model.

Statutory figures use representative recent (2024–2025) schedules and live in
``RATES`` so they can be updated without touching the logic. Always validate
against the latest SSS / PhilHealth / HDMF / BIR circulars before real use.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# --------------------------------------------------------------------------- #
#  Configurable statutory rates (representative 2024–2025 values)
# --------------------------------------------------------------------------- #
RATES = {
    "sss": {
        "employee_rate": 0.045,   # employee share of the 14% total
        "msc_floor": 4000.0,
        "msc_ceiling": 30000.0,
        "msc_step": 500.0,
    },
    "philhealth": {
        "premium_rate": 0.05,     # total premium; split 50/50 with employer
        "salary_floor": 10000.0,
        "salary_ceiling": 100000.0,
    },
    "pagibig": {
        "rate_low": 0.01,         # monthly comp <= 1,500
        "rate_high": 0.02,        # monthly comp >  1,500
        "low_threshold": 1500.0,
        "comp_ceiling": 10000.0,  # max compensation considered
    },
    # BIR TRAIN monthly withholding tax brackets:
    # (lower_bound, base_tax, rate_on_excess)
    "bir_monthly": [
        (0.0, 0.0, 0.0),
        (20833.0, 0.0, 0.15),
        (33333.0, 1875.0, 0.20),
        (66667.0, 8541.80, 0.25),
        (166667.0, 33541.80, 0.30),
        (666667.0, 183541.80, 0.35),
    ],
}


def _round2(value: float) -> float:
    return round(float(value) + 1e-9, 2)


# --------------------------------------------------------------------------- #
#  Individual statutory contributions (employee share)
# --------------------------------------------------------------------------- #
def sss_contribution(monthly_salary: float) -> float:
    cfg = RATES["sss"]
    msc = min(max(monthly_salary, cfg["msc_floor"]), cfg["msc_ceiling"])
    # Round the salary credit down to the nearest contribution step.
    msc = (msc // cfg["msc_step"]) * cfg["msc_step"]
    return _round2(msc * cfg["employee_rate"])


def philhealth_contribution(monthly_salary: float) -> float:
    cfg = RATES["philhealth"]
    base = min(max(monthly_salary, cfg["salary_floor"]), cfg["salary_ceiling"])
    total_premium = base * cfg["premium_rate"]
    return _round2(total_premium / 2)  # employee share = half


def pagibig_contribution(monthly_salary: float) -> float:
    cfg = RATES["pagibig"]
    base = min(monthly_salary, cfg["comp_ceiling"])
    rate = cfg["rate_low"] if monthly_salary <= cfg["low_threshold"] else cfg["rate_high"]
    return _round2(base * rate)


def withholding_tax(taxable_income: float) -> float:
    """Monthly BIR withholding tax on income net of mandatory contributions."""
    brackets = RATES["bir_monthly"]
    chosen = brackets[0]
    for lower, base, rate in brackets:
        if taxable_income >= lower:
            chosen = (lower, base, rate)
        else:
            break
    lower, base, rate = chosen
    return _round2(base + (taxable_income - lower) * rate)


# --------------------------------------------------------------------------- #
#  Aggregate computations
# --------------------------------------------------------------------------- #
@dataclass
class PayrollResult:
    basic_pay: float
    allowances: float
    overtime_pay: float
    gross_pay: float
    sss_ee: float
    philhealth_ee: float
    pagibig_ee: float
    taxable_income: float
    withholding_tax: float
    other_deductions: float
    total_deductions: float
    net_pay: float
    breakdown: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


def compute_overtime_pay(monthly_basic: float, ot_hours: float, multiplier: float = 1.25) -> float:
    """Overtime pay using a 22-day, 8-hour month for the hourly rate."""
    hourly = monthly_basic / 22 / 8
    return _round2(hourly * ot_hours * multiplier)


def compute_payroll(
    monthly_basic: float,
    allowances: float = 0.0,
    overtime_hours: float = 0.0,
    other_deductions: float = 0.0,
) -> PayrollResult:
    """Compute a full monthly payslip for one employee."""
    overtime_pay = compute_overtime_pay(monthly_basic, overtime_hours)
    gross = _round2(monthly_basic + allowances + overtime_pay)

    sss = sss_contribution(monthly_basic)
    philhealth = philhealth_contribution(monthly_basic)
    pagibig = pagibig_contribution(monthly_basic)
    mandatory = _round2(sss + philhealth + pagibig)

    # Taxable income excludes mandatory contributions (and de-minimis allowances).
    taxable = _round2(max(gross - allowances - mandatory, 0.0))
    tax = withholding_tax(taxable)

    total_deductions = _round2(mandatory + tax + other_deductions)
    net = _round2(gross - total_deductions)

    return PayrollResult(
        basic_pay=_round2(monthly_basic),
        allowances=_round2(allowances),
        overtime_pay=overtime_pay,
        gross_pay=gross,
        sss_ee=sss,
        philhealth_ee=philhealth,
        pagibig_ee=pagibig,
        taxable_income=taxable,
        withholding_tax=tax,
        other_deductions=_round2(other_deductions),
        total_deductions=total_deductions,
        net_pay=net,
        breakdown={
            "mandatory_contributions": mandatory,
            "hourly_rate": _round2(monthly_basic / 22 / 8),
        },
    )


def thirteenth_month_pay(monthly_basic: float, months_worked: int = 12) -> float:
    """13th-month pay = total basic salary earned during the year / 12."""
    months_worked = max(0, min(months_worked, 12))
    return _round2(monthly_basic * months_worked / 12)


def leave_encashment(monthly_basic: float, days: float) -> float:
    """Encashment per the HR manual: basic salary / 30 * days."""
    return _round2(monthly_basic / 30 * days)


def loan_amortization(principal: float, annual_rate: float, term_months: int) -> float:
    """Standard amortized monthly payment for an employee loan."""
    if term_months <= 0:
        return 0.0
    monthly_rate = annual_rate / 12
    if monthly_rate == 0:
        return _round2(principal / term_months)
    factor = (1 + monthly_rate) ** term_months
    return _round2(principal * monthly_rate * factor / (factor - 1))
