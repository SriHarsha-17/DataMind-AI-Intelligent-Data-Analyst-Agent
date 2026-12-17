from typing import Any
from langgraph.graph import StateGraph, END

from app.agents.sql_agent import SQLAnalystAgent
from app.agents.insight_agent import InsightAgent
from app.agents.visualization_agent import VisualizationAgent
from app.tools.sql_tools import (
    SQLValidationError,
    validate_sql_query,
    execute_readonly_sql,
    compute_numeric_summary,
)
from app.workflows.state import AnalysisGraphState
from app.config import get_settings


def _append_trace(state: AnalysisGraphState, step: str, status: str, detail: str | None = None) -> list[dict[str, Any]]:
    trace = list(state.get("agent_trace") or [])
    trace.append({"step": step, "status": status, "detail": detail})
    return trace


def build_analysis_graph():
    """Compile the LangGraph workflow with SQL error-correction conditional edges."""
    sql_agent = SQLAnalystAgent()
    insight_agent = InsightAgent()
    viz_agent = VisualizationAgent()

    def understand_and_generate_sql(state: AnalysisGraphState) -> dict[str, Any]:
        retry_count = state.get("retry_count", 0)
        sql_error = state.get("sql_error")
        previous_sql = state.get("sql_query")

        trace = list(state.get("agent_trace") or [])
        if retry_count == 0 and not trace:
            trace.append(
                {
                    "step": "Understanding question",
                    "status": "completed",
                    "detail": f"Analyzing schema for table {state['table_name']}",
                }
            )

        step_label = (
            "Generating SQL query"
            if retry_count == 0
            else f"Correcting SQL query (attempt {retry_count})"
        )

        try:
            gen = sql_agent.generate_sql(
                question=state["question"],
                table_name=state["table_name"],
                columns_meta=state["columns_meta"],
                recent_context=state.get("recent_context"),
                previous_sql=previous_sql,
                sql_error=sql_error,
            )
        except Exception as exc:
            trace.append({"step": step_label, "status": "failed", "detail": str(exc)})
            return {
                "sql_status": "error",
                "sql_error": f"LLM SQL generation failed: {exc}",
                "agent_trace": trace,
            }

        if gen["status"] == "unavailable":
            trace.append(
                {
                    "step": step_label,
                    "status": "completed",
                    "detail": "Requested metric or column is not in the dataset",
                }
            )
            return {
                "sql_status": "unavailable",
                "unavailable_reason": gen.get("reason")
                or "The requested information is not available in the selected dataset.",
                "sql_query": None,
                "agent_trace": trace,
            }

        trace.append({"step": step_label, "status": "completed", "detail": gen["sql"]})
        return {
            "sql_status": "ok",
            "sql_query": gen["sql"],
            "sql_error": None,
            "agent_trace": trace,
        }

    def validate_and_execute(state: AnalysisGraphState) -> dict[str, Any]:
        settings = get_settings()
        trace = list(state.get("agent_trace") or [])
        raw_sql = state.get("sql_query") or ""

        # Step 1: Deterministic SQLGlot validation
        try:
            validated_sql = validate_sql_query(
                raw_sql,
                allowed_table_name=state["table_name"],
                max_rows=settings.MAX_QUERY_ROWS,
            )
            trace.append({"step": "Validating SQL", "status": "completed", "detail": "Passed SQLGlot safety checks"})
        except SQLValidationError as exc:
            trace.append({"step": "Validating SQL", "status": "failed", "detail": str(exc)})
            return {
                "sql_error": str(exc),
                "retry_count": state.get("retry_count", 0) + 1,
                "agent_trace": trace,
            }

        # Step 2: Execute against read-only MySQL account
        try:
            res = execute_readonly_sql(validated_sql, allowed_table_name=state["table_name"])
            trace.append(
                {
                    "step": "Executing MySQL query",
                    "status": "completed",
                    "detail": f"Returned {res['row_count']} row(s) in {res['execution_time_ms']} ms",
                }
            )
            return {
                "validated_sql": res["sql"],
                "sql_query": res["sql"],
                "result_columns": res["columns"],
                "result_rows": res["rows"],
                "row_count": res["row_count"],
                "execution_time_ms": res["execution_time_ms"],
                "sql_error": None,
                "agent_trace": trace,
            }
        except Exception as exc:
            err_msg = str(exc)
            trace.append({"step": "Executing MySQL query", "status": "failed", "detail": err_msg})
            return {
                "validated_sql": validated_sql,
                "sql_error": err_msg,
                "retry_count": state.get("retry_count", 0) + 1,
                "agent_trace": trace,
            }

    def verify_results(state: AnalysisGraphState) -> dict[str, Any]:
        summary = compute_numeric_summary(
            state.get("result_columns", []),
            state.get("result_rows", []),
        )
        trace = _append_trace(
            state,
            "Verifying numerical results",
            "completed",
            f"Verified {len(summary.get('metrics', {}))} numeric column(s)",
        )
        return {"numerical_summary": summary, "agent_trace": trace}

    def analyze_insights(state: AnalysisGraphState) -> dict[str, Any]:
        insights = insight_agent.generate_insights(
            question=state["question"],
            sql_query=state.get("validated_sql") or state.get("sql_query") or "",
            columns=state.get("result_columns", []),
            rows=state.get("result_rows", []),
            numerical_summary=state.get("numerical_summary", {}),
        )
        trace = _append_trace(state, "Analyzing results", "completed", "Generated business insights")
        return {
            "direct_answer": insights["direct_answer"],
            "business_explanation": insights["business_explanation"],
            "follow_up_questions": insights["follow_up_questions"],
            "agent_trace": trace,
        }

    def build_visualization(state: AnalysisGraphState) -> dict[str, Any]:
        chart_cfg = viz_agent.generate_chart(
            question=state["question"],
            columns=state.get("result_columns", []),
            rows=state.get("result_rows", []),
        )
        trace = _append_trace(
            state,
            "Generating visualization",
            "completed",
            f"Selected chart: {chart_cfg.get('chart_type', 'none')}",
        )
        return {"chart_config": chart_cfg, "agent_trace": trace}

    def format_final(state: AnalysisGraphState) -> dict[str, Any]:
        trace = _append_trace(state, "Completed", "completed", "Analysis ready")
        return {"status": "success", "agent_trace": trace}

    def format_unavailable(state: AnalysisGraphState) -> dict[str, Any]:
        reason = state.get("unavailable_reason") or "Requested information is unavailable in this dataset."
        trace = _append_trace(state, "Completed", "completed", "Dataset limitation explained")
        return {
            "status": "unavailable",
            "direct_answer": reason,
            "business_explanation": (
                "The active dataset schema does not contain the columns or metrics required to answer this question."
            ),
            "result_columns": [],
            "result_rows": [],
            "numerical_summary": {},
            "chart_config": {"chart_type": "none", "title": "Unavailable", "x_key": None, "y_keys": [], "data": [], "kpi_items": []},
            "follow_up_questions": ["What columns are available in this dataset?", "Show overall summary metrics"],
            "agent_trace": trace,
        }

    def handle_error(state: AnalysisGraphState) -> dict[str, Any]:
        err = state.get("sql_error") or "Unknown SQL execution error."
        trace = _append_trace(state, "Failed", "failed", err)
        return {
            "status": "error",
            "direct_answer": "I could not complete a valid SQL query for this question after retrying.",
            "business_explanation": f"Execution stopped with database/validation error: {err}",
            "result_columns": [],
            "result_rows": [],
            "numerical_summary": {},
            "chart_config": {"chart_type": "none", "title": "Error", "x_key": None, "y_keys": [], "data": [], "kpi_items": []},
            "follow_up_questions": ["Try rephrasing the question using exact column names"],
            "agent_trace": trace,
        }

    def route_after_sql_gen(state: AnalysisGraphState) -> str:
        if state.get("sql_status") == "unavailable":
            return "unavailable"
        if state.get("sql_status") == "error":
            return "error"
        return "validate"

    def route_after_execute(state: AnalysisGraphState) -> str:
        if state.get("sql_error"):
            max_retries = state.get("max_retries", 2)
            # retry_count was already incremented on failure: allow up to max_retries corrections
            if state.get("retry_count", 0) <= max_retries:
                return "retry"
            return "error"
        return "verify"

    graph = StateGraph(AnalysisGraphState)
    graph.add_node("generate_sql", understand_and_generate_sql)
    graph.add_node("validate_and_execute", validate_and_execute)
    graph.add_node("verify_results", verify_results)
    graph.add_node("analyze_insights", analyze_insights)
    graph.add_node("build_visualization", build_visualization)
    graph.add_node("format_final", format_final)
    graph.add_node("format_unavailable", format_unavailable)
    graph.add_node("handle_error", handle_error)

    graph.set_entry_point("generate_sql")
    graph.add_conditional_edges(
        "generate_sql",
        route_after_sql_gen,
        {
            "validate": "validate_and_execute",
            "unavailable": "format_unavailable",
            "error": "handle_error",
        },
    )
    graph.add_conditional_edges(
        "validate_and_execute",
        route_after_execute,
        {
            "retry": "generate_sql",
            "verify": "verify_results",
            "error": "handle_error",
        },
    )
    graph.add_edge("verify_results", "analyze_insights")
    graph.add_edge("analyze_insights", "build_visualization")
    graph.add_edge("build_visualization", "format_final")
    graph.add_edge("format_final", END)
    graph.add_edge("format_unavailable", END)
    graph.add_edge("handle_error", END)

    return graph.compile()
