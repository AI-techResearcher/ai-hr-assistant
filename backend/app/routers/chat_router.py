"""Chat endpoint — drives the autonomous HR agent."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import ChatMessage, Employee
from app.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_id = payload.session_id or uuid.uuid4().hex
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Empty message.")

    db.add(ChatMessage(employee_id=user.id, session_id=session_id, role="user", content=message))
    db.commit()

    # Imported lazily so the rest of the app works without the ML stack installed.
    try:
        from app.agents.orchestrator import answer_query

        answer = answer_query(db, user, message)
    except Exception as exc:  # keep the chat resilient
        answer = (
            "The assistant is temporarily unavailable. Please ensure the LLM "
            f"provider is configured and reachable. (details: {exc})"
        )

    db.add(
        ChatMessage(
            employee_id=user.id, session_id=session_id, role="assistant", content=answer
        )
    )
    db.commit()
    return ChatResponse(answer=answer, session_id=session_id)
