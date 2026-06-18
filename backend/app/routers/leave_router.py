"""Leave self-service & approval endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, is_hr_admin
from app.database import get_db
from app.models import AuditLog, Employee, LeaveRequest, LeaveStatus, LeaveType, Role
from app.schemas import (
    LeaveBalanceOut,
    LeaveDecision,
    LeaveRequestCreate,
    LeaveRequestOut,
)
from app.services import leave_service

router = APIRouter(prefix="/api/leave", tags=["leave"])


@router.get("/balances", response_model=list[LeaveBalanceOut])
def my_balances(
    user: Employee = Depends(get_current_user), db: Session = Depends(get_db)
):
    return leave_service.list_balances(db, user)


@router.get("/types")
def leave_types(db: Session = Depends(get_db)):
    rows = db.scalars(select(LeaveType).order_by(LeaveType.name)).all()
    return [
        {
            "code": t.code,
            "name": t.name,
            "annual_days": t.annual_days,
            "encashable": t.encashable,
            "probation_eligible": t.probation_eligible,
        }
        for t in rows
    ]


@router.get("/requests", response_model=list[LeaveRequestOut])
def my_requests(
    user: Employee = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.employee_id == user.id)
        .order_by(LeaveRequest.applied_at.desc())
    ).all()
    return [LeaveRequestOut.from_model(r) for r in rows]


@router.post("/requests", response_model=LeaveRequestOut, status_code=201)
def file_request(
    payload: LeaveRequestCreate,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = leave_service.file_leave_request(
        db, user, payload.leave_type_code, payload.start_date, payload.end_date, payload.reason
    )
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    db.add(AuditLog(actor_id=user.id, action="file_leave", entity="leave_request",
                    entity_id=result["request_id"], detail=result["message"]))
    db.commit()
    req = db.get(LeaveRequest, result["request_id"])
    return LeaveRequestOut.from_model(req)


@router.get("/approvals", response_model=list[LeaveRequestOut])
def pending_approvals(
    user: Employee = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Pending requests this user can act on (their reports, or all for HR admin)."""
    if user.role == Role.employee:
        raise HTTPException(status_code=403, detail="Not permitted.")
    stmt = select(LeaveRequest).where(LeaveRequest.status == LeaveStatus.pending)
    if not is_hr_admin(user):
        report_ids = db.scalars(
            select(Employee.id).where(Employee.supervisor_id == user.id)
        ).all()
        stmt = stmt.where(LeaveRequest.employee_id.in_(report_ids or [-1]))
    rows = db.scalars(stmt.order_by(LeaveRequest.applied_at)).all()
    return [LeaveRequestOut.from_model(r) for r in rows]


@router.post("/requests/{request_id}/decision", response_model=LeaveRequestOut)
def decide(
    request_id: int,
    decision: LeaveDecision,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == Role.employee:
        raise HTTPException(status_code=403, detail="Not permitted.")
    req = db.get(LeaveRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")
    if not is_hr_admin(user) and req.employee.supervisor_id != user.id:
        raise HTTPException(status_code=403, detail="You cannot act on this request.")
    result = leave_service.decide_leave_request(db, req, user, decision.approve, decision.note)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    db.add(AuditLog(actor_id=user.id, action="decide_leave", entity="leave_request",
                    entity_id=req.id, detail=result["message"]))
    db.commit()
    return LeaveRequestOut.from_model(req)
