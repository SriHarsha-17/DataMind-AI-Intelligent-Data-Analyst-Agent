import json
import re
from typing import Any
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Safely parse a JSON object from LLM text output without eval/exec."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    raise ValueError("LLM did not return a valid JSON object.")


def format_schema_for_prompt(table_name: str, columns_meta: list[dict[str, Any]]) -> str:
    """Create a compact schema string suitable for lightweight 3B models."""
    lines = [f"Table: {table_name}", "Columns:"]
    for col in columns_meta:
        samples = ", ".join(repr(s) for s in col.get("sample_values", [])[:2])
        sample_part = f" | examples: {samples}" if samples else ""
        lines.append(
            f"- {col['name']} ({col['mysql_type']}, {col['semantic_type']}){sample_part}"
        )
    return "\n".join(lines)


class SQLAnalystAgent:
    """Agent 1: Translates natural language questions into MySQL 8 SELECT queries."""

    def __init__(self) -> None:
        settings = get_settings()
        self.llm = ChatOllama(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=settings.OLLAMA_TEMPERATURE,
            format="json",
        )

    def generate_sql(
        self,
        question: str,
        table_name: str,
        columns_meta: list[dict[str, Any]],
        recent_context: list[dict[str, Any]] | None = None,
        previous_sql: str | None = None,
        sql_error: str | None = None,
    ) -> dict[str, Any]:
        """Generate or repair a MySQL SELECT query and return structured JSON."""
        schema_text = format_schema_for_prompt(table_name, columns_meta)

        context_lines = []
        if recent_context:
            for item in recent_context[-3:]:
                q = item.get("question", "")
                s = item.get("sql_query", "")
                if q:
                    context_lines.append(f"Previous Q: {q}")
                if s:
                    context_lines.append(f"Previous SQL: {s}")
        context_block = "\n".join(context_lines) if context_lines else "None"

        system_prompt = (
            "You are a precise MySQL 8 SQL Analyst. Generate a SINGLE read-only MySQL SELECT query.\n"
            "Rules:\n"
            f"1. Query ONLY the table `{table_name}`.\n"
            "2. Use ONLY column names listed in the schema. Never invent columns.\n"
            "3. Only SELECT queries (with WHERE, GROUP BY, HAVING, ORDER BY, LIMIT, COUNT, SUM, AVG, MIN, MAX, DATE_FORMAT).\n"
            "4. For monthly trends on a DATE/DATETIME column, use DATE_FORMAT(col, '%Y-%m') AS month and ORDER BY month.\n"
            "5. Always give aggregate expressions clean aliases (e.g. SUM(revenue) AS total_revenue).\n"
            "6. If the question asks for data/columns NOT present in the schema, set status='unavailable' and explain why in reason.\n"
            "7. Respond ONLY with valid JSON: "
            '{"status": "ok"|"unavailable", "sql": "...", "reason": "..."}\n\n'
            "Examples:\n"
            f'Q: "What is the total revenue?" -> {{"status":"ok","sql":"SELECT ROUND(SUM(revenue), 2) AS total_revenue FROM {table_name}","reason":""}}\n'
            f'Q: "Show top 5 products by sales" -> {{"status":"ok","sql":"SELECT product_name, ROUND(SUM(revenue), 2) AS total_sales FROM {table_name} GROUP BY product_name ORDER BY total_sales DESC LIMIT 5","reason":""}}\n'
            f'Q: "Show monthly revenue trend" -> {{"status":"ok","sql":"SELECT DATE_FORMAT(order_date, \'%Y-%m\') AS month, ROUND(SUM(revenue), 2) AS monthly_revenue FROM {table_name} GROUP BY month ORDER BY month","reason":""}}'
        )

        if sql_error and previous_sql:
            user_prompt = (
                f"{schema_text}\n\n"
                f"User Question: {question}\n"
                f"Previous Failed SQL: {previous_sql}\n"
                f"MySQL / Validation Error: {sql_error}\n\n"
                "Fix the SQL query to resolve the error. Return JSON only."
            )
        else:
            user_prompt = (
                f"{schema_text}\n\n"
                f"Recent Conversation Context:\n{context_block}\n\n"
                f"Current Question: {question}\n\n"
                "Return JSON only."
            )

        response = self.llm.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        raw_content = response.content if isinstance(response.content, str) else str(response.content)
        parsed = _extract_json_object(raw_content)

        status = str(parsed.get("status", "ok")).lower()
        if status not in {"ok", "unavailable"}:
            status = "ok"

        return {
            "status": status,
            "sql": str(parsed.get("sql", "")).strip(),
            "reason": str(parsed.get("reason", "")).strip(),
        }
