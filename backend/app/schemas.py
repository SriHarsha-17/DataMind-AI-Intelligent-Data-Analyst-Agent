from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Health & Settings Schemas
# ---------------------------------------------------------------------------
class LLMStatus(BaseModel):
    provider: str = "NVIDIA NIM"
    connected: bool
    base_url: str
    configured_model: str
    api_key_configured: bool
    model_available: bool
    available_models: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class MySQLStatus(BaseModel):
    connected: bool
    readonly_connected: bool
    host: str
    port: int
    database: str
    app_user: str
    readonly_user: str
    version: Optional[str] = None
    error: Optional[str] = None
    readonly_error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    app_name: str = "DataMind AI"
    mysql: MySQLStatus
    llm: LLMStatus


# ---------------------------------------------------------------------------
# Dataset Schemas
# ---------------------------------------------------------------------------
class ColumnInfo(BaseModel):
    name: str
    original_name: str
    pandas_dtype: str
    mysql_type: str
    semantic_type: str  # numeric | categorical | datetime | text | boolean
    missing_count: int = 0
    unique_count: int = 0
    sample_values: list[Any] = Field(default_factory=list)


class DatasetVersionOut(BaseModel):
    id: int
    dataset_id: int
    version_number: int
    table_name: str
    is_original: bool
    cleaning_summary: Optional[dict[str, Any]] = None
    row_count: int
    column_count: int
    missing_count: int
    duplicate_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetOut(BaseModel):
    id: int
    name: str
    original_filename: str
    file_type: str
    active_table_name: str
    active_version: int
    row_count: int
    column_count: int
    missing_count: int
    duplicate_count: int
    columns_json: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DatasetDetailOut(DatasetOut):
    profile_json: Optional[dict[str, Any]] = None
    versions: list[DatasetVersionOut] = Field(default_factory=list)


class DatasetRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class DatasetPreviewResponse(BaseModel):
    dataset_id: int
    table_name: str
    page: int
    page_size: int
    total_rows: int
    total_pages: int
    columns: list[str]
    rows: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# EDA & Data Cleaning Schemas
# ---------------------------------------------------------------------------
class DatasetEDAResponse(BaseModel):
    dataset_id: int
    dataset_name: str
    overview: dict[str, Any]
    numerical_stats: list[dict[str, Any]]
    categorical_stats: list[dict[str, Any]]
    missing_by_column: list[dict[str, Any]]
    correlations: dict[str, Any]
    distributions: list[dict[str, Any]]
    summary_findings: Optional[list[str]] = None


class CleaningRequest(BaseModel):
    remove_duplicates: bool = False
    numeric_fill_strategy: Optional[str] = Field(default=None, pattern="^(mean|median)$")
    categorical_fill_strategy: Optional[str] = Field(default=None, pattern="^(mode)$")
    trim_whitespace: bool = False
    type_conversions: dict[str, str] = Field(default_factory=dict)
    confirm_apply: bool = False


class CleaningPreviewResponse(BaseModel):
    dataset_id: int
    original_stats: dict[str, Any]
    recommended_operations: list[str]
    proposed_stats: dict[str, Any]
    preview_rows: list[dict[str, Any]]
    applied: bool = False
    new_version: Optional[DatasetVersionOut] = None


# ---------------------------------------------------------------------------
# AI Analyst & Conversation Schemas
# ---------------------------------------------------------------------------
class AnalyzeRequest(BaseModel):
    dataset_id: int
    question: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[int] = None


class ChartConfig(BaseModel):
    chart_type: str  # bar | line | pie | donut | scatter | kpi | none
    title: str
    x_key: Optional[str] = None
    y_keys: list[str] = Field(default_factory=list)
    data: list[dict[str, Any]] = Field(default_factory=list)
    kpi_items: list[dict[str, Any]] = Field(default_factory=list)


class AgentStepTrace(BaseModel):
    step: str
    status: str  # completed | failed | skipped
    detail: Optional[str] = None


class AnalyzeResponse(BaseModel):
    conversation_id: int
    message_id: int
    analysis_id: int
    dataset_id: int
    question: str
    status: str  # success | unavailable | error
    direct_answer: str
    business_explanation: str
    sql_query: Optional[str] = None
    result_columns: list[str] = Field(default_factory=list)
    result_rows: list[dict[str, Any]] = Field(default_factory=list)
    numerical_summary: dict[str, Any] = Field(default_factory=dict)
    chart_config: Optional[ChartConfig] = None
    follow_up_questions: list[str] = Field(default_factory=list)
    agent_trace: list[AgentStepTrace] = Field(default_factory=list)
    retry_count: int = 0
    execution_time_ms: int = 0
    error_message: Optional[str] = None


class MessageOut(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    sql_query: Optional[str] = None
    result_preview_json: Optional[dict[str, Any]] = None
    chart_config_json: Optional[dict[str, Any]] = None
    insight_json: Optional[dict[str, Any]] = None
    agent_trace_json: Optional[list[dict[str, Any]]] = None
    execution_time_ms: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: int
    dataset_id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut] = Field(default_factory=list)


class ConversationCreateRequest(BaseModel):
    dataset_id: int
    title: Optional[str] = "New Analysis"


# ---------------------------------------------------------------------------
# Report & Dashboard Schemas
# ---------------------------------------------------------------------------
class ReportCreateRequest(BaseModel):
    dataset_id: int
    analysis_id: Optional[int] = None
    title: Optional[str] = None


class ReportOut(BaseModel):
    id: int
    dataset_id: int
    analysis_id: Optional[int] = None
    title: str
    question: Optional[str] = None
    sql_query: Optional[str] = None
    insights_json: Optional[dict[str, Any]] = None
    numerical_results_json: Optional[dict[str, Any]] = None
    file_path: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CsvExportRequest(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    filename: str = "query_results.csv"
