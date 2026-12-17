from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.services.report_service import _render_pdf
from app.workflows import analysis_graph


def test_pdf_report_generation(tmp_path: Path):
    pdf_path = tmp_path / "test_report.pdf"
    _render_pdf(
        output_path=pdf_path,
        title="Test Retail Analysis Report",
        dataset_name="retail_sales_synthetic",
        overview={"Total Rows": 1000, "Total Columns": 11},
        numerical_stats=[
            {"column": "revenue", "count": 1000, "mean": 250.5, "median": 180.0, "min": 12.99, "max": 1749.95, "std": 195.2}
        ],
        findings=["Dataset contains 1,000 records across 11 columns."],
        question="What is the total revenue?",
        sql_query="SELECT SUM(revenue) AS total_revenue FROM ds_1_v1_retail",
        result_preview={"columns": ["total_revenue"], "rows": [{"total_revenue": 250500.0}]},
        insight_data={
            "direct_answer": "Total revenue is 250,500.00.",
            "business_explanation": "Computed from all 1,000 sales transactions.",
        },
    )
    assert pdf_path.exists()
    content = pdf_path.read_bytes()
    assert content.startswith(b"%PDF")
    assert len(content) > 1000


def test_langgraph_sql_error_correction_loop():
    call_counter = {"gen": 0, "exec": 0}

    def fake_generate_sql(self, question, table_name, columns_meta, recent_context=None, previous_sql=None, sql_error=None):
        call_counter["gen"] += 1
        if call_counter["gen"] == 1:
            return {"status": "ok", "sql": f"SELECT bad_col FROM {table_name}", "reason": ""}
        return {"status": "ok", "sql": f"SELECT SUM(revenue) AS total_revenue FROM {table_name}", "reason": ""}

    def fake_execute(sql, allowed_table_name):
        call_counter["exec"] += 1
        if "bad_col" in sql:
            raise RuntimeError("Unknown column 'bad_col' in 'field list'")
        return {
            "sql": sql,
            "columns": ["total_revenue"],
            "rows": [{"total_revenue": 12345.67}],
            "row_count": 1,
            "execution_time_ms": 12,
        }

    def fake_insights(self, question, sql_query, columns, rows, numerical_summary):
        return {
            "direct_answer": "Total revenue is 12,345.67.",
            "business_explanation": "Verified after SQL correction.",
            "follow_up_questions": ["Show revenue by region"],
        }

    with (
        patch.object(analysis_graph.SQLAnalystAgent, "generate_sql", fake_generate_sql),
        patch.object(analysis_graph, "execute_readonly_sql", fake_execute),
        patch.object(analysis_graph.InsightAgent, "generate_insights", fake_insights),
    ):
        graph = analysis_graph.build_analysis_graph()
        final_state = graph.invoke(
            {
                "dataset_id": 1,
                "table_name": "ds_1_v1_retail",
                "columns_meta": [{"name": "revenue", "mysql_type": "DOUBLE", "semantic_type": "numeric"}],
                "question": "What is the total revenue?",
                "recent_context": [],
                "max_retries": 2,
                "retry_count": 0,
                "agent_trace": [],
            }
        )

    assert final_state["status"] == "success"
    assert final_state["retry_count"] == 1
    assert call_counter["gen"] == 2
    assert final_state["result_rows"][0]["total_revenue"] == 12345.67


def test_langgraph_stops_after_max_retries():
    def always_bad_sql(self, question, table_name, columns_meta, recent_context=None, previous_sql=None, sql_error=None):
        return {"status": "ok", "sql": "DROP TABLE ds_1_v1_retail", "reason": ""}

    with patch.object(analysis_graph.SQLAnalystAgent, "generate_sql", always_bad_sql):
        graph = analysis_graph.build_analysis_graph()
        final_state = graph.invoke(
            {
                "dataset_id": 1,
                "table_name": "ds_1_v1_retail",
                "columns_meta": [{"name": "revenue", "mysql_type": "DOUBLE", "semantic_type": "numeric"}],
                "question": "Drop everything",
                "recent_context": [],
                "max_retries": 2,
                "retry_count": 0,
                "agent_trace": [],
            }
        )

    assert final_state["status"] == "error"
    assert final_state["retry_count"] == 3


def test_api_csv_export_and_health():
    client = TestClient(app)
    res = client.post(
        "/api/reports/export-csv",
        json={
            "columns": ["region", "revenue"],
            "rows": [{"region": "North", "revenue": 500}],
            "filename": "test_out.csv",
        },
    )
    assert res.status_code == 200
    assert "region,revenue" in res.text
    assert "North,500" in res.text
