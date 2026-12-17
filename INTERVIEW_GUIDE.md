# DataMind AI — Technical Interview Guide

This guide explains every architectural choice and implementation detail of **DataMind AI** in clear, interview-ready terms.

---

## 1. What is an AI Data Analyst Agent?
Unlike a simple chatbot that predicts plausible-sounding text from memory, an AI Data Analyst Agent connects a language model to real data tools: schema inspection, query generation, static validation, database execution, numerical verification, and chart rendering. Every number shown to the user is computed by MySQL or Pandas on the actual uploaded dataset.

## 2. Why use LangGraph?
LangGraph models the analytical pipeline as an explicit **directed state graph** with conditional edges:
- Every step (`generate_sql`, `validate_and_execute`, `verify_results`, `analyze_insights`, `build_visualization`) reads and updates a typed `AnalysisGraphState`.
- Conditional routing cleanly implements a bounded **SQL error-correction loop** (up to `MAX_SQL_RETRIES = 2`), branching back to SQL generation when validation or MySQL execution returns an error, or branching early when a requested column does not exist in the dataset.
- Streaming node updates (`stream_mode="updates"`) powers the real-time Agent Activity Panel via SSE without fabricating progress.

## 3. Why use Ollama?
Ollama provides a lightweight local HTTP inference runtime (`http://localhost:11434`) with zero cloud API costs, complete data privacy (uploaded datasets and query results never leave the user's laptop), and straightforward integration through `langchain-ollama`'s `ChatOllama`.

## 4. Why use Qwen 2.5 3B?
`qwen2.5:3b` (~1.9 GB) runs comfortably on a standard student laptop CPU or entry-level GPU while offering strong structured JSON adherence and SQL syntax accuracy for focused single-table schemas. Because 3B models can struggle with unconstrained native tool-calling or huge prompts, DataMind AI uses:
- `temperature=0` and Ollama JSON mode (`format="json"`),
- Compact schema descriptions with 2 sample values per column,
- 3 concise MySQL few-shot examples,
- Strict Pydantic/JSON parsing and SQLGlot validation rather than trusting raw LLM output.

## 5. How does Text-to-SQL work?
1. The backend retrieves the active dataset's `active_table_name` and `columns_json` (column names, MySQL types, semantic types, sample values) plus up to 3 recent Q&A pairs from conversation history.
2. `SQLAnalystAgent` prompts `qwen2.5:3b` to return `{"status": "ok"|"unavailable", "sql": "...", "reason": "..."}`.
3. `validate_sql_query()` parses the SQL into an AST with **SQLGlot** (`read="mysql"`), verifying:
   - Single `SELECT` or `UNION` statement only (blocks `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, etc.),
   - No forbidden functions (`SLEEP`, `BENCHMARK`, `LOAD_FILE`, `USER`, `VERSION`, etc.) or `INTO OUTFILE`,
   - Only the approved active dataset table is referenced (never metadata tables like `datasets` or `messages`, nor `information_schema`),
   - A `LIMIT` (<= `MAX_QUERY_ROWS`, default 1000) is always enforced.
4. `execute_readonly_sql()` executes the validated SQL through a separate MySQL account (`datamind_reader`) that only holds `SELECT` privileges on `ds_*` data tables.

## 6. How does SQL error correction work?
If SQLGlot rejects the query or MySQL raises a runtime error (for example, `Unknown column` or `GROUP BY` syntax issues), the `validate_and_execute` node captures the exact error string, increments `retry_count`, and routes via a LangGraph conditional edge back to `SQLAnalystAgent` with the failed SQL and exact error message. After 2 correction attempts (`retry_count > MAX_SQL_RETRIES`), the graph stops cleanly and reports the database error to the user.

## 7. How are hallucinations reduced?
1. **No raw data in prompts**: Full datasets are never stuffed into the LLM context; only schema + 2 sample values go to the SQL Agent.
2. **Database-backed math**: Aggregations (`SUM`, `AVG`, `COUNT`, `MIN`, `MAX`) run in MySQL or Pandas.
3. **Deterministic verification node**: `compute_numeric_summary()` computes exact row counts, sums, averages, mins, and maxes in Python before `InsightAgent` runs.
4. **Grounded Insight prompting**: `InsightAgent` only sees the actual returned rows (up to 20) and verified numeric summary.
5. **Explicit unavailability**: If a user asks about columns missing from the schema, the SQL Agent returns `status="unavailable"` instead of inventing column names.

## 8. How does the application generate charts?
`VisualizationAgent` delegates to deterministic rules in `chart_tools.py` (`build_chart_config`):
- 1 row with numeric columns -> **KPI Card**
- Question asks for trend / monthly / over time, or has a date axis -> **Line Chart**
- 2 numeric columns with scatter/correlation intent -> **Scatter Plot**
- User asks for pie or donut (<= 12 categories) -> **Pie / Donut Chart**
- Categorical column + numeric metrics -> **Bar Chart**
The frontend `ChartRenderer.jsx` renders these configs interactively with Recharts.

## 9. How does the system store datasets?
- **Application Metadata** (`datasets`, `dataset_versions`, `conversations`, `messages`, `analysis_history`, `generated_reports`) is managed via SQLAlchemy ORM using `datamind_app`.
- **Uploaded Data** is sanitized (`sanitize_identifier`, `sanitize_columns`), typed, and stored in dedicated MySQL tables (`ds_<dataset_id>_v<version>_<slug>`).
- **Data Cleaning** writes a new versioned table (`v2`, `v3`, ...) and updates `datasets.active_version`, preserving the original `v1` table intact.

## 10. What are the limitations of the project?
- Single-dataset scope per query (no automated multi-table joins across separate uploads).
- Lightweight 3B model accuracy depends on clear column names and unambiguous phrasing.
- Designed for single-user local deployment rather than multi-tenant cloud auth.
