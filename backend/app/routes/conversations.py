from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ConversationCreateRequest, ConversationDetailOut, ConversationOut
from app.services import conversation_service

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    dataset_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    return conversation_service.list_conversations(db, dataset_id=dataset_id)


@router.post("", response_model=ConversationOut, status_code=201)
def create_conversation(
    payload: ConversationCreateRequest,
    db: Session = Depends(get_db),
):
    return conversation_service.create_conversation(
        db=db,
        dataset_id=payload.dataset_id,
        title=payload.title,
    )


@router.get("/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(conversation_id: int, db: Session = Depends(get_db)):
    return conversation_service.get_conversation_or_404(db, conversation_id)


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conversation_service.delete_conversation(db, conversation_id)
    return {"message": f"Conversation {conversation_id} deleted."}
