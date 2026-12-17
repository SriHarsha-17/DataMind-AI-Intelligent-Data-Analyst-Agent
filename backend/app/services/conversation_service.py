from typing import Any
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Conversation, Message
from app.services.dataset_service import get_dataset_or_404


def create_conversation(db: Session, dataset_id: int, title: str | None = None) -> Conversation:
    dataset = get_dataset_or_404(db, dataset_id)
    conv = Conversation(
        dataset_id=dataset.id,
        title=(title or f"Analysis: {dataset.name}")[:255],
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def list_conversations(db: Session, dataset_id: int | None = None) -> list[Conversation]:
    query = db.query(Conversation)
    if dataset_id is not None:
        query = query.filter(Conversation.dataset_id == dataset_id)
    return query.order_by(Conversation.updated_at.desc()).all()


def get_conversation_or_404(db: Session, conversation_id: int) -> Conversation:
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found.")
    return conv


def delete_conversation(db: Session, conversation_id: int) -> None:
    conv = get_conversation_or_404(db, conversation_id)
    db.delete(conv)
    db.commit()


def get_recent_context(db: Session, conversation_id: int, limit: int = 4) -> list[dict[str, Any]]:
    """Return the most recent Q/A pairs in the conversation for follow-up context."""
    msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.id.desc())
        .limit(limit * 2)
        .all()
    )
    msgs.reverse()

    pairs: list[dict[str, Any]] = []
    pending_question: str | None = None
    for m in msgs:
        if m.role == "user":
            pending_question = m.content
        elif m.role == "assistant" and pending_question is not None:
            pairs.append(
                {
                    "question": pending_question,
                    "sql_query": m.sql_query or "",
                    "answer": m.content,
                }
            )
            pending_question = None

    return pairs[-limit:]
