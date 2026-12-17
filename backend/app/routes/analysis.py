from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AnalysisHistory
from app.schemas import AnalyzeRequest, AnalyzeResponse
from app.services import analysis_service

router = APIRouter(prefix="/api/analysis", tags=["AI Analyst"])


@router.post("/ask", response_model=AnalyzeResponse)
def ask_analyst(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    return analysis_service.run_analysis(
        db=db,
        dataset_id=payload.dataset_id,
        question=payload.question,
        conversation_id=payload.conversation_id,
    )


@router.post("/stream")
def stream_analyst(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    return StreamingResponse(
        analysis_service.stream_analysis(
            db=db,
            dataset_id=payload.dataset_id,
            question=payload.question,
            conversation_id=payload.conversation_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history")
def get_analysis_history(
    dataset_id: Optional[int] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(AnalysisHistory)
    if dataset_id is not None:
        q = q.filter(AnalysisHistory.dataset_id == dataset_id)
    rows = q.order_by(AnalysisHistory.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "conversation_id": r.conversation_id,
            "question": r.question,
            "sql_query": r.sql_query,
            "status": r.status,
            "error_message": r.error_message,
            "retry_count": r.retry_count,
            "row_count": r.row_count,
            "execution_time_ms": r.execution_time_ms,
            "created_at": r.created_at,
        }
        for r in rows
    ]
