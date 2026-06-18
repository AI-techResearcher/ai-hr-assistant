"""Employee finance endpoints: reimbursements & loans."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import AuditLog, Employee, Loan, Reimbursement
from app.schemas import ReimbursementCreate, ReimbursementOut

router = APIRouter(prefix="/api/finance", tags=["finance"])


@router.get("/reimbursements", response_model=list[ReimbursementOut])
def my_reimbursements(
    user: Employee = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.scalars(
        select(Reimbursement)
        .where(Reimbursement.employee_id == user.id)
        .order_by(Reimbursement.filed_at.desc())
    ).all()
    return [ReimbursementOut.from_model(r) for r in rows]


@router.post("/reimbursements", response_model=ReimbursementOut, status_code=201)
def file_reimbursement(
    payload: ReimbursementCreate,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = Reimbursement(
        employee_id=user.id,
        category=payload.category,
        description=payload.description,
        amount=payload.amount,
        receipt_ref=payload.receipt_ref,
    )
    db.add(claim)
    db.flush()
    db.add(AuditLog(actor_id=user.id, action="file_reimbursement",
                    entity="reimbursement", entity_id=claim.id,
                    detail=f"{payload.category}: {payload.amount}"))
    db.commit()
    return ReimbursementOut.from_model(claim)


@router.get("/loans")
def my_loans(
    user: Employee = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.scalars(select(Loan).where(Loan.employee_id == user.id)).all()
    return [
        {
            "loan_type": loan.loan_type,
            "principal": float(loan.principal),
            "balance": float(loan.balance),
            "monthly_amortization": float(loan.monthly_amortization),
            "term_months": loan.term_months,
            "status": loan.status,
        }
        for loan in rows
    ]
