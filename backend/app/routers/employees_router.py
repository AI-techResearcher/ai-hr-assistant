"""Employee profile & directory endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, is_hr_admin
from app.database import get_db
from app.models import Employee
from app.schemas import EmployeeOut

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("/me", response_model=EmployeeOut)
def my_profile(user: Employee = Depends(get_current_user)) -> EmployeeOut:
    return EmployeeOut.from_model(user)


@router.get("", response_model=list[EmployeeOut])
def list_employees(
    user: Employee = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[EmployeeOut]:
    """HR admins see everyone; managers see their direct reports; others see self."""
    if is_hr_admin(user):
        rows = db.scalars(select(Employee).order_by(Employee.full_name)).all()
    else:
        rows = db.scalars(
            select(Employee).where(Employee.supervisor_id == user.id)
        ).all()
        rows = [user, *rows]
    return [EmployeeOut.from_model(e) for e in rows]


@router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(
    employee_id: int,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    if employee_id != user.id and not is_hr_admin(user):
        raise HTTPException(status_code=403, detail="Not permitted.")
    target = db.get(Employee, employee_id)
    if not target:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return EmployeeOut.from_model(target)
