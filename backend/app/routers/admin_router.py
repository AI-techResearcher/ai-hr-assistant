"""HR analytics dashboard — aggregate metrics for HR admins."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import require_roles
from app.database import get_db
from app.models import (
    ClaimStatus,
    Department,
    Employee,
    EmploymentStatus,
    LeaveRequest,
    LeaveStatus,
    Reimbursement,
    Role,
)
from app.services import payroll_ph

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
def stats(
    _: Employee = Depends(require_roles(Role.hr_admin)),
    db: Session = Depends(get_db),
):
    headcount = db.scalar(select(func.count(Employee.id))) or 0
    probation = db.scalar(
        select(func.count(Employee.id)).where(
            Employee.employment_status == EmploymentStatus.probation
        )
    ) or 0

    by_dept = []
    for dept in db.scalars(select(Department).order_by(Department.name)).all():
        count = db.scalar(
            select(func.count(Employee.id)).where(Employee.department_id == dept.id)
        ) or 0
        by_dept.append({"department": dept.name, "headcount": count})

    pending_leave = db.scalar(
        select(func.count(LeaveRequest.id)).where(
            LeaveRequest.status == LeaveStatus.pending
        )
    ) or 0
    pending_claims = db.scalar(
        select(func.count(Reimbursement.id)).where(
            Reimbursement.status == ClaimStatus.pending
        )
    ) or 0

    # Estimated total monthly net payroll across the company.
    total_net = 0.0
    total_gross = 0.0
    for emp in db.scalars(select(Employee)).all():
        res = payroll_ph.compute_payroll(monthly_basic=float(emp.basic_pay))
        total_net += res.net_pay
        total_gross += res.gross_pay

    return {
        "headcount": headcount,
        "probationary": probation,
        "regular": headcount - probation,
        "headcount_by_department": by_dept,
        "pending_leave_requests": pending_leave,
        "pending_reimbursements": pending_claims,
        "estimated_monthly_gross_payroll": round(total_gross, 2),
        "estimated_monthly_net_payroll": round(total_net, 2),
    }
