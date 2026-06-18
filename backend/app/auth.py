"""Authentication & role-based access control.

Replaces the original name+ID login (which was trivially spoofable and exposed
every employee's salary) with proper password hashing and signed JWTs.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Employee, Role

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


# --------------------------------------------------------------------------- #
#  Password hashing (bcrypt directly — avoids passlib/bcrypt version friction)
# --------------------------------------------------------------------------- #
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# --------------------------------------------------------------------------- #
#  JWT
# --------------------------------------------------------------------------- #
def create_access_token(employee: Employee) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(employee.id),
        "email": employee.email,
        "role": employee.role.value,
        "name": employee.full_name,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


# --------------------------------------------------------------------------- #
#  Dependencies
# --------------------------------------------------------------------------- #
def authenticate(db: Session, email: str, password: str) -> Employee | None:
    employee = db.scalar(select(Employee).where(Employee.email == email.lower()))
    if not employee or not employee.is_active:
        return None
    if not verify_password(password, employee.hashed_password):
        return None
    return employee


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> Employee:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
        employee_id = int(payload.get("sub"))
    except (jwt.PyJWTError, TypeError, ValueError) as exc:
        raise credentials_exc from exc

    employee = db.get(Employee, employee_id)
    if employee is None or not employee.is_active:
        raise credentials_exc
    return employee


def require_roles(*roles: Role):
    """Dependency factory restricting an endpoint to the given roles."""

    def _checker(user: Employee = Depends(get_current_user)) -> Employee:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return _checker


def is_hr_admin(user: Employee) -> bool:
    return user.role == Role.hr_admin
