"""Authentication endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.auth import authenticate, create_access_token, get_current_user
from app.database import get_db
from app.models import Employee
from app.schemas import EmployeeOut, Token

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(
    form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
) -> Token:
    """Log in with email (as username) + password; returns a JWT."""
    employee = authenticate(db, form.username, form.password)
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )
    token = create_access_token(employee)
    return Token(
        access_token=token,
        role=employee.role.value,
        name=employee.full_name,
        employee_id=employee.id,
    )


@router.get("/me", response_model=EmployeeOut)
def me(user: Employee = Depends(get_current_user)) -> EmployeeOut:
    return EmployeeOut.from_model(user)
