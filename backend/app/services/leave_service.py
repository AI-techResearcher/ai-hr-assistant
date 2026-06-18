"""Leave engine — eligibility, balances and request filing.

Policy parameters are read from the ``LeaveType`` table (seeded from the HR
manual), so eligibility is *computed from data* rather than hard-coded.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
)


@dataclass
class EligibilityResult:
    eligible: bool
    reason: str


def count_working_days(start: date, end: date) -> int:
    """Inclusive count of weekdays (Mon–Fri) between two dates."""
    if end < start:
        return 0
    days = 0
    cur = start
    while cur <= end:
        if cur.weekday() < 5:  # 0=Mon … 4=Fri
            days += 1
        cur += timedelta(days=1)
    return days


def get_leave_type(db: Session, code_or_name: str) -> LeaveType | None:
    code = code_or_name.strip().lower()
    stmt = select(LeaveType).where(
        (LeaveType.code == code.upper()) | (LeaveType.name.ilike(f"%{code_or_name}%"))
    )
    return db.scalars(stmt).first()


def get_or_create_balance(
    db: Session, employee: Employee, leave_type: LeaveType, year: int
) -> LeaveBalance:
    balance = db.scalar(
        select(LeaveBalance).where(
            LeaveBalance.employee_id == employee.id,
            LeaveBalance.leave_type_id == leave_type.id,
            LeaveBalance.year == year,
        )
    )
    if balance is None:
        balance = LeaveBalance(
            employee_id=employee.id,
            leave_type_id=leave_type.id,
            year=year,
            accrued=leave_type.annual_days,
            used=0,
            carried_over=0,
        )
        db.add(balance)
        db.flush()
    return balance


def check_eligibility(employee: Employee, leave_type: LeaveType) -> EligibilityResult:
    """Determine whether an employee may take a given leave type."""
    if employee.is_probationary and not leave_type.probation_eligible:
        return EligibilityResult(
            False,
            f"Employees on probation are not eligible for {leave_type.name}.",
        )
    return EligibilityResult(True, "Eligible.")


def list_balances(db: Session, employee: Employee, year: int | None = None) -> list[dict]:
    year = year or date.today().year
    rows = db.scalars(
        select(LeaveBalance).where(
            LeaveBalance.employee_id == employee.id, LeaveBalance.year == year
        )
    ).all()
    result = []
    for b in rows:
        result.append(
            {
                "leave_type": b.leave_type.name,
                "code": b.leave_type.code,
                "accrued": b.accrued,
                "carried_over": b.carried_over,
                "used": b.used,
                "available": b.available,
            }
        )
    return result


def file_leave_request(
    db: Session,
    employee: Employee,
    leave_type_code: str,
    start: date,
    end: date,
    reason: str | None = None,
) -> dict:
    """Validate and persist a leave request. Returns a result dict."""
    leave_type = get_leave_type(db, leave_type_code)
    if leave_type is None:
        return {"ok": False, "message": f"Unknown leave type '{leave_type_code}'."}

    eligibility = check_eligibility(employee, leave_type)
    if not eligibility.eligible:
        return {"ok": False, "message": eligibility.reason}

    days = count_working_days(start, end)
    if days <= 0:
        return {"ok": False, "message": "The leave date range is invalid."}

    year = start.year
    balance = get_or_create_balance(db, employee, leave_type, year)
    if days > balance.available:
        return {
            "ok": False,
            "message": (
                f"Insufficient balance: you requested {days} day(s) of "
                f"{leave_type.name} but only {balance.available} day(s) remain."
            ),
        }

    request = LeaveRequest(
        employee_id=employee.id,
        leave_type_id=leave_type.id,
        start_date=start,
        end_date=end,
        days=days,
        reason=reason,
        status=LeaveStatus.pending,
    )
    db.add(request)
    db.flush()

    return {
        "ok": True,
        "request_id": request.id,
        "message": (
            f"Leave request #{request.id} filed: {days} day(s) of {leave_type.name} "
            f"from {start.isoformat()} to {end.isoformat()} — status PENDING "
            f"(awaiting your supervisor's approval). Remaining balance after approval "
            f"would be {round(balance.available - days, 2)} day(s)."
        ),
        "days": days,
        "remaining_if_approved": round(balance.available - days, 2),
    }


def decide_leave_request(
    db: Session,
    request: LeaveRequest,
    approver: Employee,
    approve: bool,
    note: str | None = None,
) -> dict:
    """Approve or reject a pending leave request and adjust balances."""
    if request.status != LeaveStatus.pending:
        return {"ok": False, "message": f"Request is already {request.status.value}."}

    request.approver_id = approver.id
    request.decided_at = datetime.utcnow()
    request.decision_note = note

    if approve:
        balance = get_or_create_balance(
            db, request.employee, request.leave_type, request.start_date.year
        )
        balance.used += request.days
        request.status = LeaveStatus.approved
        msg = f"Leave request #{request.id} approved."
    else:
        request.status = LeaveStatus.rejected
        msg = f"Leave request #{request.id} rejected."

    db.flush()
    return {"ok": True, "message": msg, "status": request.status.value}
