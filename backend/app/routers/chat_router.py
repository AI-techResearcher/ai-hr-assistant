"""Chat endpoint — drives the autonomous HR agent."""
from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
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


@router.post("/stream")
def chat_stream(
    payload: ChatRequest,
    user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-Sent-Events variant: streams the answer progressively.

    Emits `data: {"delta": "..."}` events as the answer is produced, then a
    final `data: {"done": true, "session_id": "..."}` event.
    """
    session_id = payload.session_id or uuid.uuid4().hex
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Empty message.")

    db.add(ChatMessage(employee_id=user.id, session_id=session_id, role="user", content=message))
    db.commit()

    def event_stream():
        collected: list[str] = []
        try:
            from app.agents.orchestrator import stream_answer

            for delta in stream_answer(db, user, message):
                collected.append(delta)
                yield f"data: {json.dumps({'delta': delta})}\n\n"
        except Exception as exc:
            fallback = (
                "The assistant is temporarily unavailable. Please ensure the LLM "
                f"provider is configured and reachable. (details: {exc})"
            )
            collected = [fallback]
            yield f"data: {json.dumps({'delta': fallback})}\n\n"

        answer = "".join(collected).strip()
        db.add(
            ChatMessage(
                employee_id=user.id, session_id=session_id, role="assistant", content=answer
            )
        )
        db.commit()
        yield f"data: {json.dumps({'done': True, 'session_id': session_id})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
