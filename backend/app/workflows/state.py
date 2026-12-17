from typing import Any, TypedDict


class AnalysisGraphState(TypedDict, total=False):
    dataset_id: int
    table_name: str
    columns_meta: list[dict[str, Any]]
    question: str
    recent_context: list[dict[str, Any]]
    max_retries: int

    # SQL generation & execution state
    retry_count: int
    sql_status: str  # ok | unavailable
    unavailable_reason: str
    sql_query: str
    validated_sql: str
    sql_error: str | None

    # Execution outputs
    result_columns: list[str]
    result_rows: list[dict[str, Any]]
    row_count: int
    execution_time_ms: int
    numerical_summary: dict[str, Any]

    # Insight & Visualization outputs
    direct_answer: str
    business_explanation: str
    follow_up_questions: list[str]
    chart_config: dict[str, Any]

    # Final status & live execution trace
    status: str  # success | unavailable | error
    agent_trace: list[dict[str, Any]]
