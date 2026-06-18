"""Idempotent database seeding.

Populates leave types (policy-as-data from the HR manual), departments,
employees (from employees.csv), leave balances, and a little sample finance
data so the app is demo-ready out of the box.

Run manually:  python -m app.seed.seed_data [--force]
"""
from __future__ import annotations

import csv
import os
import sys
from datetime import date, timedelta

from dateutil import parser as dateparser
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import (
    ClaimStatus,
    Department,
    Employee,
    EmploymentStatus,
    Holiday,
    LeaveBalance,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Loan,
    Reimbursement,
    Role,
)

CSV_PATH = os.path.join(os.path.dirname(__file__), "employees.csv")

# Policy-as-data: parameters lifted from the HR Policy Manual.
LEAVE_TYPES = [
    # code, name, annual, accrual/mo, carryover, encashable, prob_elig, prob_accr, med_cert
    ("VL", "Vacation Leave", 15, 1.25, 30, True, False, 0, False),
    ("SL", "Sick Leave", 15, 1.25, 30, False, True, 0.625, True),
    ("SIL", "Service Incentive Leave", 5, 0, 0, True, False, 0, False),
    ("PAT", "Paternity Leave", 7, 0, 0, False, True, 0, False),
    ("MAT", "Maternity Leave", 105, 0, 0, False, True, 0, False),
    ("VAW", "Violence Against Women Leave", 10, 0, 0, False, True, 0, False),
    ("SPL", "Single Parent Leave", 7, 0, 0, False, True, 0, False),
    ("BRV", "Bereavement Leave", 5, 0, 0, False, True, 0, False),
    ("COMP", "Compassionate Leave", 3, 0, 0, False, True, 0, False),
    ("MARR", "Marriage Leave", 5, 0, 0, False, True, 0, False),
    ("STUD", "Study/Examination Leave", 5, 0, 0, False, False, 0, False),
    ("PERS", "Personal Leave", 3, 0, 0, False, True, 0, False),
]

DEPT_CODES = {
    "Executive": "EXEC",
    "Human Resources": "HR",
    "Finance": "FIN",
    "Engineering": "ENG",
    "Sales": "SALES",
    "Operations": "OPS",
    "Marketing": "MKTG",
}


def _parse_date(value: str):
    value = (value or "").strip()
    if not value:
        return None
    return dateparser.parse(value).date()


def seed_leave_types(db: Session) -> None:
    for code, name, annual, accr, carry, enc, pe, pa, mc in LEAVE_TYPES:
        if db.scalar(select(LeaveType).where(LeaveType.code == code)):
            continue
        db.add(
            LeaveType(
                code=code,
                name=name,
                annual_days=annual,
                accrual_per_month=accr,
                max_carryover=carry,
                encashable=enc,
                probation_eligible=pe,
                probation_accrual_per_month=pa,
                requires_medical_cert=mc,
            )
        )
    db.flush()


def seed_departments(db: Session) -> None:
    for name, code in DEPT_CODES.items():
        if db.scalar(select(Department).where(Department.code == code)):
            continue
        db.add(Department(name=name, code=code))
    db.flush()


def seed_employees(db: Session) -> None:
    with open(CSV_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    dept_by_name = {d.name: d for d in db.scalars(select(Department)).all()}

    # Pass 1: create employees without supervisor links.
    for r in rows:
        if db.scalar(select(Employee).where(Employee.employee_code == r["employee_code"])):
            continue
        dept = dept_by_name.get(r["department"])
        status = (
            EmploymentStatus.probation
            if r["employment_status"].lower().startswith("prob")
            else EmploymentStatus.permanent
        )
        db.add(
            Employee(
                employee_code=r["employee_code"],
                full_name=r["full_name"],
                email=r["email"].lower(),
                position=r["position"],
                rank=r["rank"],
                gender=r["gender"] or None,
                birth_date=_parse_date(r["birth_date"]),
                department_id=dept.id if dept else None,
                hire_date=_parse_date(r["hire_date"]) or date.today(),
                regularization_date=_parse_date(r["regularization_date"]),
                employment_status=status,
                basic_pay=float(r["basic_pay"]),
                role=Role(r["role"]),
                hashed_password=hash_password(settings.seed_default_password),
                is_active=True,
            )
        )
    db.flush()

    # Pass 2: link supervisors and department heads.
    by_code = {e.employee_code: e for e in db.scalars(select(Employee)).all()}
    for r in rows:
        emp = by_code.get(r["employee_code"])
        sup = by_code.get(r["supervisor_code"].strip()) if r["supervisor_code"].strip() else None
        if emp and sup:
            emp.supervisor_id = sup.id
    # First manager found per department becomes the head.
    for dept in dept_by_name.values():
        head = db.scalar(
            select(Employee).where(
                Employee.department_id == dept.id, Employee.role == Role.manager
            )
        )
        if head:
            dept.head_id = head.id
    db.flush()


def seed_balances(db: Session) -> None:
    year = date.today().year
    leave_types = db.scalars(select(LeaveType)).all()
    for emp in db.scalars(select(Employee)).all():
        for lt in leave_types:
            exists = db.scalar(
                select(LeaveBalance).where(
                    LeaveBalance.employee_id == emp.id,
                    LeaveBalance.leave_type_id == lt.id,
                    LeaveBalance.year == year,
                )
            )
            if exists:
                continue
            # Probationary staff get the reduced/zero accrual where applicable.
            if emp.employment_status == EmploymentStatus.probation:
                accrued = lt.annual_days if lt.probation_eligible else 0
                if lt.code == "SL":
                    accrued = 7.5  # reduced sick-leave accrual on probation
            else:
                accrued = lt.annual_days
            db.add(
                LeaveBalance(
                    employee_id=emp.id,
                    leave_type_id=lt.id,
                    year=year,
                    accrued=accrued,
                    used=0,
                    carried_over=0,
                )
            )
    db.flush()


def seed_samples(db: Session) -> None:
    """A little sample finance / leave data so dashboards aren't empty."""
    if db.scalar(select(Holiday)):
        return
    year = date.today().year
    holidays = [
        (date(year, 1, 1), "New Year's Day", "regular"),
        (date(year, 4, 9), "Araw ng Kagitingan", "regular"),
        (date(year, 5, 1), "Labor Day", "regular"),
        (date(year, 6, 12), "Independence Day", "regular"),
        (date(year, 12, 25), "Christmas Day", "regular"),
        (date(year, 12, 30), "Rizal Day", "regular"),
    ]
    for d, name, t in holidays:
        db.add(Holiday(holiday_date=d, name=name, type=t))

    alex = db.scalar(select(Employee).where(Employee.employee_code == "1005676"))
    karen = db.scalar(select(Employee).where(Employee.employee_code == "3001"))
    if alex:
        db.add(
            Reimbursement(
                employee_id=alex.id,
                category="Travel",
                description="Client visit transportation",
                amount=1250.00,
                status=ClaimStatus.pending,
            )
        )
        db.add(
            Loan(
                employee_id=alex.id,
                loan_type="SSS Salary Loan",
                principal=20000.00,
                balance=15000.00,
                monthly_amortization=1750.00,
                interest_rate=0.10,
                term_months=12,
                start_date=date(year, 1, 15),
            )
        )
    if karen:
        db.add(
            LeaveRequest(
                employee_id=karen.id,
                leave_type_id=db.scalar(select(LeaveType.id).where(LeaveType.code == "VL")),
                start_date=date.today() + timedelta(days=14),
                end_date=date.today() + timedelta(days=15),
                days=2,
                reason="Family trip",
                status=LeaveStatus.pending,
            )
        )
    db.flush()


def run_seed(force: bool = False) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        already = db.scalar(select(Employee).limit(1))
        if already and not force and not settings.force_reseed:
            print("Database already seeded; skipping. Use --force to reseed.")
            return
        seed_leave_types(db)
        seed_departments(db)
        seed_employees(db)
        seed_balances(db)
        seed_samples(db)
        db.commit()
        print(
            f"Seed complete: {len(db.scalars(select(Employee)).all())} employees, "
            f"{len(db.scalars(select(LeaveType)).all())} leave types."
        )
    finally:
        db.close()


if __name__ == "__main__":
    run_seed(force="--force" in sys.argv)
