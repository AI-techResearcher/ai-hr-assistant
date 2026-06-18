"""Unit tests for the deterministic Philippine payroll engine."""
from app.services import payroll_ph as p


def test_individual_contributions_basic():
    assert p.sss_contribution(20000) == 900.0
    assert p.philhealth_contribution(20000) == 500.0
    assert p.pagibig_contribution(20000) == 200.0


def test_contribution_ceilings():
    # SSS salary credit caps at 30,000.
    assert p.sss_contribution(100000) == p.sss_contribution(30000)
    # Pag-IBIG compensation caps at 10,000 -> 2% = 200.
    assert p.pagibig_contribution(100000) == 200.0


def test_pagibig_low_bracket():
    assert p.pagibig_contribution(1500) == 15.0  # 1% of 1,500


def test_withholding_tax_brackets():
    assert p.withholding_tax(18400) == 0.0          # below 20,833 -> tax-exempt
    assert p.withholding_tax(47200) == 4648.40      # 1,875 + 20% over 33,333


def test_compute_payroll_no_tax():
    res = p.compute_payroll(monthly_basic=20000)
    assert res.gross_pay == 20000.0
    assert res.total_deductions == 1600.0
    assert res.withholding_tax == 0.0
    assert res.net_pay == 18400.0


def test_compute_payroll_with_tax():
    res = p.compute_payroll(monthly_basic=50000)
    assert res.sss_ee == 1350.0
    assert res.philhealth_ee == 1250.0
    assert res.pagibig_ee == 200.0
    assert res.withholding_tax == 4648.40
    assert res.net_pay == 42551.60


def test_thirteenth_month_and_encashment():
    assert p.thirteenth_month_pay(50000, months_worked=12) == 50000.0
    assert p.thirteenth_month_pay(50000, months_worked=6) == 25000.0
    assert p.leave_encashment(30000, 5) == 5000.0


def test_loan_amortization_zero_interest():
    assert p.loan_amortization(12000, 0.0, 12) == 1000.0
