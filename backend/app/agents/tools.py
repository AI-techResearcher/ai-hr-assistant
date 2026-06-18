"""Tools available to the HR assistant agent.

Every tool is *scoped to the authenticated user*: personal data, payroll and
leave actions operate only on the logged-in employee unless that user is an
HR admin. This fixes the original prototype's privacy hole, where a pandas REPL
exposed every employee's salary to anyone who logged in.
"""
from __future__ import annotations

import ast
import operator as op

from dateutil import parser as dateparser
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee, Role
from app.services import leave_service, payroll_ph

# --------------------------------------------------------------------------- #
#  Safe calculator (no eval of arbitrary code)
# --------------------------------------------------------------------------- #
_ALLOWED_OPS = {
    ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
    ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg, ast.UAdd: op.pos,
    ast.FloorDiv: op.floordiv,
}


def _safe_eval(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, int | float):
            return node.value
        raise ValueError("Only numbers are allowed.")
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported expression.")


def calculator(expression: str) -> str:
    try:
        tree = ast.parse(expression, mode="eval")
        return str(_safe_eval(tree.body))
    except Exception:
        return "I could not evaluate that arithmetic expression."


# --------------------------------------------------------------------------- #
#  Tool implementations (plain functions; wrapped for LangChain in build_tools)
# --------------------------------------------------------------------------- #
def policy_lookup(query: str) -> str:
    """Retrieve the most relevant HR policy passages for a question."""
    try:
        from app.agents.vectorstore import get_retriever

        docs = get_retriever(k=4).invoke(query)
    except Exception as exc:  # retrieval unavailable
        return f"Policy retrieval is currently unavailable ({exc})."
    if not docs:
        return "No relevant policy passage was found."
    passages = "\n\n".join(
        f"[HR Policy Manual #{d.metadata.get('chunk', '?')}]\n{d.page_content.strip()}"
        for d in docs
    )
    return f"Relevant HR policy excerpts:\n\n{passages}"


def my_profile(db: Session, user: Employee) -> str:
    dept = user.department.name if user.department else "N/A"
    sup = user.supervisor.full_name if user.supervisor else "N/A"
    return (
        f"Name: {user.full_name}\nEmployee code: {user.employee_code}\n"
        f"Position: {user.position}\nRank: {user.rank}\nDepartment: {dept}\n"
        f"Supervisor: {sup}\nEmployment status: {user.employment_status.value}\n"
        f"Hire date: {user.hire_date.isoformat()}"
    )


def my_leave_balances(db: Session, user: Employee) -> str:
    balances = leave_service.list_balances(db, user)
    if not balances:
        return "You have no leave balances on record for this year."
    lines = [
        f"- {b['leave_type']} ({b['code']}): {b['available']} day(s) available "
        f"(accrued {b['accrued']}, carried over {b['carried_over']}, used {b['used']})"
        for b in balances
    ]
    return "Your leave balances for this year:\n" + "\n".join(lines)


def file_leave(db: Session, user: Employee, raw: str) -> str:
    """Input format: 'LEAVE_TYPE | START_DATE | END_DATE | REASON(optional)'."""
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 3:
        return (
            "To file leave, provide: 'LEAVE_TYPE | START_DATE | END_DATE | REASON'. "
            "Example: 'Vacation Leave | 2026-07-06 | 2026-07-07 | Family trip'."
        )
    leave_type, start_s, end_s = parts[0], parts[1], parts[2]
    reason = parts[3] if len(parts) > 3 else None
    try:
        start = dateparser.parse(start_s, dayfirst=False).date()
        end = dateparser.parse(end_s, dayfirst=False).date()
    except (ValueError, OverflowError):
        return "I couldn't understand the dates. Use a format like 2026-07-06."
    result = leave_service.file_leave_request(db, user, leave_type, start, end, reason)
    db.commit()
    return result["message"]


def compute_my_payroll(db: Session, user: Employee) -> str:
    basic = float(user.basic_pay)
    res = payroll_ph.compute_payroll(monthly_basic=basic)
    return (
        f"Estimated monthly payroll for {user.full_name} (basic PHP {basic:,.2f}):\n"
        f"- Gross pay: PHP {res.gross_pay:,.2f}\n"
        f"- SSS: PHP {res.sss_ee:,.2f}\n"
        f"- PhilHealth: PHP {res.philhealth_ee:,.2f}\n"
        f"- Pag-IBIG: PHP {res.pagibig_ee:,.2f}\n"
        f"- Withholding tax: PHP {res.withholding_tax:,.2f}\n"
        f"- Total deductions: PHP {res.total_deductions:,.2f}\n"
        f"- NET PAY: PHP {res.net_pay:,.2f}\n"
        "You can download an official payslip PDF from the Payslip panel."
    )


def thirteenth_month(db: Session, user: Employee) -> str:
    amount = payroll_ph.thirteenth_month_pay(float(user.basic_pay))
    return f"Your estimated 13th-month pay (full year) is PHP {amount:,.2f}."


def directory_lookup(db: Session, user: Employee, name: str) -> str:
    """HR-admin only: look up another employee's basic record."""
    if user.role != Role.hr_admin:
        return (
            "Access denied: only HR administrators can look up other employees. "
            "You can ask about your own information."
        )
    target = db.scalar(select(Employee).where(Employee.full_name.ilike(f"%{name}%")))
    if not target:
        return f"No employee found matching '{name}'."
    dept = target.department.name if target.department else "N/A"
    return (
        f"{target.full_name} ({target.employee_code}) — {target.position}, {dept}; "
        f"status {target.employment_status.value}; basic pay PHP "
        f"{float(target.basic_pay):,.2f}."
    )


# --------------------------------------------------------------------------- #
#  LangChain wrapping
# --------------------------------------------------------------------------- #
def build_tools(db: Session, user: Employee):
    """Build the LangChain Tool list bound to this request's user + session."""
    from langchain_core.tools import Tool

    return [
        Tool(
            name="HR_Policy",
            func=policy_lookup,
            description=(
                "Look up company HR policies (leave, attendance, overtime, "
                "encashment, probation rules). Input: the policy question."
            ),
        ),
        Tool(
            name="My_Profile",
            func=lambda _="": my_profile(db, user),
            description="Get the current employee's own profile and employment details.",
        ),
        Tool(
            name="My_Leave_Balances",
            func=lambda _="": my_leave_balances(db, user),
            description="Get the current employee's own leave balances for this year.",
        ),
        Tool(
            name="File_Leave_Request",
            func=lambda raw: file_leave(db, user, raw),
            description=(
                "File a leave request for the current employee. Input format: "
                "'LEAVE_TYPE | START_DATE | END_DATE | REASON'."
            ),
        ),
        Tool(
            name="My_Payroll",
            func=lambda _="": compute_my_payroll(db, user),
            description=(
                "Compute the current employee's estimated monthly net pay with "
                "SSS, PhilHealth, Pag-IBIG and BIR withholding tax deductions."
            ),
        ),
        Tool(
            name="My_13th_Month_Pay",
            func=lambda _="": thirteenth_month(db, user),
            description="Estimate the current employee's 13th-month pay.",
        ),
        Tool(
            name="Employee_Directory",
            func=lambda name: directory_lookup(db, user, name),
            description=(
                "HR-admin only: look up another employee by name. Non-admins are "
                "denied. Input: the employee's name."
            ),
        ),
        Tool(
            name="Calculator",
            func=calculator,
            description="Evaluate a basic arithmetic expression. Input: the expression.",
        ),
    ]
