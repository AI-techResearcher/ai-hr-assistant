"""Payroll & payslip endpoints (self-service, computed by real code)."""
from __future__ import annotations

import calendar
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import get_current_user, is_hr_admin
from app.database import get_db
from app.models import Employee, Payslip
from app.schemas import PayrollOut
from app.services import payroll_ph
from app.services.payslip_pdf import generate_payslip_pdf

router = APIRouter(prefix="/api/payroll", tags=["payroll"])


def _resolve_target(db: Session, user: Employee, employee_id: int | None) -> Employee:
    if employee_id is None or employee_id == user.id:
        return user
    if not is_hr_admin(user):
        raise HTTPException(status_code=403, detail="Not permitted.")
    target = db.get(Employee, employee_id)
    if not target:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return target


@router.get("/me", response_model=PayrollOut)
def my_payroll(
    employee_id: int | None = None,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = _resolve_target(db, user, employee_id)
    res = payroll_ph.compute_payroll(monthly_basic=float(target.basic_pay))
    return PayrollOut(**{k: res.as_dict()[k] for k in PayrollOut.model_fields})


@router.get("/me/13th-month")
def my_13th_month(
    user: Employee = Depends(get_current_user),
):
    return {"thirteenth_month_pay": payroll_ph.thirteenth_month_pay(float(user.basic_pay))}


@router.get("/me/payslip")
def my_payslip(
    employee_id: int | None = None,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = _resolve_target(db, user, employee_id)
    res = payroll_ph.compute_payroll(monthly_basic=float(target.basic_pay))

    today = date.today()
    start = today.replace(day=1)
    end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    dept = target.department.name if target.department else "N/A"

    path = generate_payslip_pdf(
        employee_name=target.full_name,
        employee_code=target.employee_code,
        position=target.position,
        department=dept,
        period_start=start,
        period_end=end,
        result=res,
    )
    db.add(
        Payslip(
            employee_id=target.id,
            period_start=start,
            period_end=end,
            basic_pay=res.basic_pay,
            allowances=res.allowances,
            overtime_pay=res.overtime_pay,
            gross_pay=res.gross_pay,
            sss_ee=res.sss_ee,
            philhealth_ee=res.philhealth_ee,
            pagibig_ee=res.pagibig_ee,
            withholding_tax=res.withholding_tax,
            other_deductions=res.other_deductions,
            total_deductions=res.total_deductions,
            net_pay=res.net_pay,
            pdf_path=path,
        )
    )
    db.commit()
    return FileResponse(
        path, media_type="application/pdf", filename=path.split("/")[-1]
    )
