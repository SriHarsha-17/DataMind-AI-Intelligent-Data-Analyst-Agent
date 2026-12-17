import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any
import sqlglot
from sqlglot import exp
from sqlalchemy import text

from app.config import get_settings
from app.database import get_readonly_engine

FORBIDDEN_METADATA_TABLES = {
    "datasets",
    "dataset_versions",
    "conversations",
    "messages",
    "analysis_history",
    "generated_reports",
    "information_schema",
    "mysql",
    "performance_schema",
    "sys",
}

FORBIDDEN_FUNCTIONS = {
    "SLEEP",
    "BENCHMARK",
    "LOAD_FILE",
    "INTO_OUTFILE",
    "USER",
    "CURRENT_USER",
    "SESSION_USER",
    "SYSTEM_USER",
    "VERSION",
    "DATABASE",
    "SCHEMA",
    "GET_LOCK",
    "RELEASE_LOCK",
    "IS_FREE_LOCK",
    "IS_USED_LOCK",
    "UUID",
    "SYS_EVAL",
}

FORBIDDEN_EXPRESSION_TYPES = tuple(
    cls
    for name in (
        "Insert",
        "Update",
        "Delete",
        "Drop",
        "Alter",
        "Create",
        "Command",
        "Grant",
        "Set",
        "Lock",
        "Into",
        "Use",
        "Transaction",
        "Commit",
        "Rollback",
        "TruncateTable",
    )
    if (cls := getattr(exp, name, None)) is not None
)


class SQLValidationError(Exception):
    """Raised when an AI-generated SQL query fails safety or syntax checks."""


def strip_markdown_sql(raw_sql: str) -> str:
    """Remove accidental markdown fences or trailing semicolons from LLM SQL output."""
    sql = raw_sql.strip()
    if sql.startswith("```"):
        lines = sql.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        sql = "\n".join(lines).strip()
    return sql.rstrip(";").strip()


def validate_sql_query(sql: str, allowed_table_name: str, max_rows: int | None = None) -> str:
    """
    Validate AI-generated SQL using SQLGlot AST inspection.

    Rules enforced:
    1. Exactly one statement.
    2. Must be a SELECT (or UNION of SELECTs) — no DML/DDL/admin commands.
    3. Must not contain INTO OUTFILE / INTO DUMPFILE or unsafe MySQL functions.
    4. Every referenced non-CTE table must match `allowed_table_name` and never
       reference metadata or system tables.
    5. Automatically enforces LIMIT <= max_rows.
    """
    settings = get_settings()
    row_cap = max_rows or settings.MAX_QUERY_ROWS

    cleaned = strip_markdown_sql(sql)
    if not cleaned:
        raise SQLValidationError("SQL query is empty.")

    lowered = cleaned.lower()
    if "into outfile" in lowered or "into dumpfile" in lowered:
        raise SQLValidationError("File output clauses (INTO OUTFILE / DUMPFILE) are forbidden.")

    try:
        parsed = sqlglot.parse(cleaned, read="mysql")
    except Exception as exc:
        raise SQLValidationError(f"SQL syntax error: {exc}") from exc

    if len(parsed) != 1 or parsed[0] is None:
        raise SQLValidationError("Exactly one SQL SELECT statement is permitted.")

    tree = parsed[0]

    if not isinstance(tree, (exp.Select, exp.Union)):
        raise SQLValidationError("Only read-only SELECT queries are permitted.")

    # Block any forbidden AST node types anywhere in the tree
    for node in tree.walk():
        if FORBIDDEN_EXPRESSION_TYPES and isinstance(node, FORBIDDEN_EXPRESSION_TYPES):
            raise SQLValidationError(f"Forbidden SQL operation detected: {type(node).__name__}.")

        if isinstance(node, exp.Anonymous):
            fn_name = (node.name or "").upper()
            if fn_name in FORBIDDEN_FUNCTIONS:
                raise SQLValidationError(f"Unsafe SQL function '{fn_name}' is not allowed.")

        if isinstance(node, exp.Func):
            fn_sql_name = node.sql_name().upper() if hasattr(node, "sql_name") else ""
            if fn_sql_name in FORBIDDEN_FUNCTIONS:
                raise SQLValidationError(f"Unsafe SQL function '{fn_sql_name}' is not allowed.")

    # Collect CTE alias names so WITH cte AS (...) queries work safely
    cte_names = {
        cte.alias_or_name.lower()
        for cte in tree.find_all(exp.CTE)
        if cte.alias_or_name
    }

    allowed_lower = allowed_table_name.lower()
    tables_found = list(tree.find_all(exp.Table))
    if not tables_found:
        raise SQLValidationError(f"Query must reference the active dataset table '{allowed_table_name}'.")

    for tbl in tables_found:
        db_part = (tbl.db or "").lower()
        tbl_name = (tbl.name or "").lower()

        if db_part in FORBIDDEN_METADATA_TABLES:
            raise SQLValidationError(f"Access to schema '{tbl.db}' is forbidden.")
        if db_part and db_part != settings.MYSQL_DATABASE.lower():
            raise SQLValidationError(f"Cross-database access ('{tbl.db}') is forbidden.")
        if tbl_name in FORBIDDEN_METADATA_TABLES:
            raise SQLValidationError(f"Access to metadata/system table '{tbl.name}' is forbidden.")
        if tbl_name in cte_names:
            continue
        if tbl_name != allowed_lower:
            raise SQLValidationError(
                f"Unauthorized table '{tbl.name}'. Only '{allowed_table_name}' may be queried."
            )

    # Enforce row limit on outer query
    limit_node = tree.args.get("limit")
    if limit_node is None:
        tree = tree.limit(row_cap)
    else:
        try:
            limit_expr = limit_node.expression
            if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
                if int(limit_expr.this) > row_cap:
                    tree = tree.limit(row_cap)
        except Exception:
            tree = tree.limit(row_cap)

    return tree.sql(dialect="mysql")


def _serialize_db_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return round(float(val), 4)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    return val


def execute_readonly_sql(sql: str, allowed_table_name: str) -> dict[str, Any]:
    """Validate SQL and execute it using the dedicated read-only MySQL account."""
    settings = get_settings()
    validated_sql = validate_sql_query(sql, allowed_table_name, max_rows=settings.MAX_QUERY_ROWS)

    engine = get_readonly_engine()
    start = time.perf_counter()
    with engine.connect() as conn:
        result = conn.execute(text(validated_sql))
        columns = list(result.keys())
        raw_rows = result.fetchmany(settings.MAX_QUERY_ROWS)
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    rows: list[dict[str, Any]] = []
    for row in raw_rows:
        rows.append({col: _serialize_db_value(val) for col, val in zip(columns, row)})

    return {
        "sql": validated_sql,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "execution_time_ms": elapsed_ms,
    }


def compute_numeric_summary(columns: list[str], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministically summarize numeric columns in the SQL query result."""
    if not rows or not columns:
        return {"row_count": 0, "metrics": {}}

    metrics: dict[str, Any] = {}
    for col in columns:
        nums = [
            float(r[col])
            for r in rows
            if isinstance(r.get(col), (int, float)) and not isinstance(r.get(col), bool)
        ]
        if nums:
            metrics[col] = {
                "sum": round(sum(nums), 2),
                "avg": round(sum(nums) / len(nums), 2),
                "min": round(min(nums), 2),
                "max": round(max(nums), 2),
                "non_null_count": len(nums),
            }

    return {"row_count": len(rows), "metrics": metrics}
