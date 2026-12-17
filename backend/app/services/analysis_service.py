import json
import time
from typing import Any, Generator
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AnalysisHistory, Conversation, Message
from app.services.conversation_service import (
    create_conversation,
    get_conversation_or_404,
    get_recent_context,
)
from app.services.dataset_service import get_dataset_or_404
from app.workflows.analysis_graph import build_analysis_graph

_compiled_graph = None


def get_compiled_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_analysis_graph()
    return _compiled_graph


def _prepare_analysis_context(
    db: Session,
    dataset_id: int,
    question: str,
    conversation_id: int | None = None,
) -> tuple[Any, Conversation, list[dict[str, Any]]]:
    dataset = get_dataset_or_404(db, dataset_id)
    if conversation_id is not None:
        conv = get_conversation_or_404(db, conversation_id)
        if conv.dataset_id != dataset.id:
            conv = create_conversation(db, dataset.id, title=question[:80])
    else:
        conv = create_conversation(db, dataset.id, title=question[:80])

    user_msg = Message(conversation_id=conv.id, role="user", content=question)
    db.add(user_msg)
    db.commit()

    recent_context = get_recent_context(db, conv.id, limit=4)
    return dataset, conv, recent_context


def _persist_analysis_result(
    db: Session,
    dataset_id: int,
    conversation_id: int,
    question: str,
    final_state: dict[str, Any],
    total_ms: int,
) -> dict[str, Any]:
    status = final_state.get("status", "error")
    sql_query = final_state.get("validated_sql") or final_state.get("sql_query")
    result_columns = final_state.get("result_columns") or []
    result_rows = final_state.get("result_rows") or []
    chart_config = final_state.get("chart_config")
    numerical_summary = final_state.get("numerical_summary") or {}
    direct_answer = final_state.get("direct_answer") or ""
    business_explanation = final_state.get("business_explanation") or ""
    follow_ups = final_state.get("follow_up_questions") or []
    agent_trace = final_state.get("agent_trace") or []
    retry_count = int(final_state.get("retry_count", 0))
    error_message = final_state.get("sql_error")

    history = AnalysisHistory(
        dataset_id=dataset_id,
        conversation_id=conversation_id,
        question=question,
        sql_query=sql_query,
        status=status,
        error_message=error_message,
        retry_count=retry_count,
        row_count=len(result_rows),
        execution_time_ms=total_ms,
    )
    db.add(history)
    db.flush()

    assistant_msg = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=direct_answer,
        sql_query=sql_query,
        result_preview_json={
            "columns": result_columns,
            "rows": result_rows[:100],
            "total_rows": len(result_rows),
        },
        chart_config_json=chart_config,
        insight_json={
            "direct_answer": direct_answer,
            "business_explanation": business_explanation,
            "numerical_summary": numerical_summary,
            "follow_up_questions": follow_ups,
            "status": status,
        },
        agent_trace_json=agent_trace,
        execution_time_ms=total_ms,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conversation_id,
        "message_id": assistant_msg.id,
        "analysis_id": history.id,
        "dataset_id": dataset_id,
        "question": question,
        "status": status,
        "direct_answer": direct_answer,
        "business_explanation": business_explanation,
        "sql_query": sql_query,
        "result_columns": result_columns,
        "result_rows": result_rows,
        "numerical_summary": numerical_summary,
        "chart_config": chart_config,
        "follow_up_questions": follow_ups,
        "agent_trace": agent_trace,
        "retry_count": retry_count,
        "execution_time_ms": total_ms,
        "error_message": error_message,
    }


def run_analysis(
    db: Session,
    dataset_id: int,
    question: str,
    conversation_id: int | None = None,
) -> dict[str, Any]:
    """Execute the full LangGraph analytical workflow synchronously and persist results."""
    settings = get_settings()
    dataset, conv, recent_context = _prepare_analysis_context(
        db, dataset_id, question, conversation_id
    )

    graph = get_compiled_graph()
    initial_state = {
        "dataset_id": dataset.id,
        "table_name": dataset.active_table_name,
        "columns_meta": dataset.columns_json,
        "question": question,
        "recent_context": recent_context,
        "max_retries": settings.MAX_SQL_RETRIES,
        "retry_count": 0,
        "agent_trace": [],
    }

    start = time.perf_counter()
    final_state = graph.invoke(initial_state)
    total_ms = int((time.perf_counter() - start) * 1000)

    return _persist_analysis_result(db, dataset.id, conv.id, question, final_state, total_ms)


def stream_analysis(
    db: Session,
    dataset_id: int,
    question: str,
    conversation_id: int | None = None,
) -> Generator[str, None, None]:
    """Stream real LangGraph node execution stages via SSE, then emit final result."""
    settings = get_settings()
    dataset, conv, recent_context = _prepare_analysis_context(
        db, dataset_id, question, conversation_id
    )

    graph = get_compiled_graph()
    initial_state = {
        "dataset_id": dataset.id,
        "table_name": dataset.active_table_name,
        "columns_meta": dataset.columns_json,
        "question": question,
        "recent_context": recent_context,
        "max_retries": settings.MAX_SQL_RETRIES,
        "retry_count": 0,
        "agent_trace": [],
    }

    start = time.perf_counter()
    merged_state: dict[str, Any] = dict(initial_state)

    try:
        for update in graph.stream(initial_state, stream_mode="updates"):
            for _node_name, node_payload in update.items():
                if isinstance(node_payload, dict):
                    merged_state.update(node_payload)
                    trace = merged_state.get("agent_trace") or []
                    if trace:
                        yield f"event: stage\ndata: {json.dumps(trace[-1])}\n\n"

        total_ms = int((time.perf_counter() - start) * 1000)
        final_response = _persist_analysis_result(
            db, dataset.id, conv.id, question, merged_state, total_ms
        )
        yield f"event: result\ndata: {json.dumps(final_response)}\n\n"
    except Exception as exc:
        err_payload = {"detail": str(exc)}
        yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"
