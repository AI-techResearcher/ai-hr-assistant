"""Pydantic request/response models for the API."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    name: str
    employee_id: int


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_code: str
    full_name: str
    email: str
    position: str
    rank: str
    department_id: int | None = None
    employment_status: str
    role: str
    hire_date: date

    @classmethod
    def from_model(cls, e) -> EmployeeOut:
        return cls(
            id=e.id,
            employee_code=e.employee_code,
            full_name=e.full_name,
            email=e.email,
            position=e.position,
            rank=e.rank,
            department_id=e.department_id,
            employment_status=e.employment_status.value,
            role=e.role.value,
            hire_date=e.hire_date,
        )


class LeaveBalanceOut(BaseModel):
    leave_type: str
    code: str
    accrued: float
    carried_over: float
    used: float
    available: float


class LeaveRequestCreate(BaseModel):
    leave_type_code: str = Field(..., examples=["VL"])
    start_date: date
    end_date: date
    reason: str | None = None


class LeaveRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    leave_type_id: int
    start_date: date
    end_date: date
    days: float
    reason: str | None
    status: str
    applied_at: datetime

    @classmethod
    def from_model(cls, r) -> LeaveRequestOut:
        return cls(
            id=r.id,
            leave_type_id=r.leave_type_id,
            start_date=r.start_date,
            end_date=r.end_date,
            days=r.days,
            reason=r.reason,
            status=r.status.value,
            applied_at=r.applied_at,
        )


class LeaveDecision(BaseModel):
    approve: bool
    note: str | None = None


class PayrollOut(BaseModel):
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


class ReimbursementCreate(BaseModel):
    category: str
    description: str | None = None
    amount: float = Field(..., gt=0)
    receipt_ref: str | None = None


class ReimbursementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    category: str
    description: str | None
    amount: float
    status: str
    filed_at: datetime

    @classmethod
    def from_model(cls, r) -> ReimbursementOut:
        return cls(
            id=r.id,
            category=r.category,
            description=r.description,
            amount=float(r.amount),
            status=r.status.value,
            filed_at=r.filed_at,
        )


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    session_id: str


class LoginRequest(BaseModel):
    email: str
    password: str
