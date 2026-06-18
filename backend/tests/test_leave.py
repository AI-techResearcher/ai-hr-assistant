"""Unit tests for leave helpers and eligibility."""
from datetime import date

from app.models import Employee, EmploymentStatus, LeaveType
from app.services import leave_service


def test_count_working_days_excludes_weekends():
    # 2024-01-01 (Mon) .. 2024-01-05 (Fri) = 5 working days
    assert leave_service.count_working_days(date(2024, 1, 1), date(2024, 1, 5)) == 5
    # A full weekend has zero working days
    assert leave_service.count_working_days(date(2024, 1, 6), date(2024, 1, 7)) == 0
    # Reversed range is zero
    assert leave_service.count_working_days(date(2024, 1, 5), date(2024, 1, 1)) == 0


def _emp(status):
    return Employee(employment_status=status)


def test_probation_blocks_vacation_leave():
    vl = LeaveType(code="VL", name="Vacation Leave", probation_eligible=False)
    assert leave_service.check_eligibility(_emp(EmploymentStatus.probation), vl).eligible is False
    assert leave_service.check_eligibility(_emp(EmploymentStatus.permanent), vl).eligible is True


def test_probation_allows_sick_leave():
    sl = LeaveType(code="SL", name="Sick Leave", probation_eligible=True)
    assert leave_service.check_eligibility(_emp(EmploymentStatus.probation), sl).eligible is True
