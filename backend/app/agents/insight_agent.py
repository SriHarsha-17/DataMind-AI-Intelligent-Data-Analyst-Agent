import json
from typing import Any
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.agents.sql_agent import _extract_json_object


class InsightAgent:
    """Agent 2: Interprets verified SQL query results into concise business insights."""

    def __init__(self) -> None:
        settings = get_settings()
        self.llm = ChatOllama(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=settings.OLLAMA_TEMPERATURE,
            format="json",
        )

    def generate_insights(
        self,
        question: str,
        sql_query: str,
        columns: list[str],
        rows: list[dict[str, Any]],
        numerical_summary: dict[str, Any],
    ) -> dict[str, Any]:
        """Produce direct answer, business explanation, and follow-up questions strictly from results."""
        if not rows:
            return {
                "direct_answer": "The query executed successfully, but no matching records were found.",
                "business_explanation": "No rows matched the criteria in the active dataset.",
                "follow_up_questions": [
                    "Show overall summary statistics for this dataset",
                    "List the top 10 records in the dataset",
                ],
            }

        sample_rows = rows[:20]
        system_prompt = (
            "You are a concise Business Data Analyst. Summarize ONLY the provided SQL query results.\n"
            "Rules:\n"
            "1. Never invent numbers, columns, or facts not present in the provided rows or summary.\n"
            "2. Keep direct_answer to 1-2 clear sentences answering the question with exact numbers.\n"
            "3. Keep business_explanation to 2-3 sentences highlighting key patterns, leaders, or comparisons.\n"
            "4. Suggest 3 short, relevant follow_up_questions based on the columns.\n"
            "5. Respond ONLY with valid JSON: "
            '{"direct_answer": "...", "business_explanation": "...", "follow_up_questions": ["...", "...", "..."]}'
        )

        user_prompt = (
            f"Question: {question}\n"
            f"SQL Executed: {sql_query}\n"
            f"Total Returned Rows: {len(rows)}\n"
            f"Columns: {columns}\n"
            f"Verified Numeric Summary: {json.dumps(numerical_summary)}\n"
            f"Result Rows (up to 20): {json.dumps(sample_rows)}\n\n"
            "Return JSON only."
        )

        try:
            response = self.llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            raw = response.content if isinstance(response.content, str) else str(response.content)
            parsed = _extract_json_object(raw)
            direct_answer = str(parsed.get("direct_answer", "")).strip()
            explanation = str(parsed.get("business_explanation", "")).strip()
            follow_ups = parsed.get("follow_up_questions", [])
            if not isinstance(follow_ups, list):
                follow_ups = []
            follow_ups = [str(q).strip() for q in follow_ups if str(q).strip()][:3]

            if not direct_answer:
                direct_answer = self._fallback_direct_answer(columns, rows)
            if not explanation:
                explanation = f"Analysis returned {len(rows)} row(s) from the active dataset."

            return {
                "direct_answer": direct_answer,
                "business_explanation": explanation,
                "follow_up_questions": follow_ups
                or [
                    "Break this down further by category",
                    "Show the top 5 entries by value",
                ],
            }
        except Exception:
            return {
                "direct_answer": self._fallback_direct_answer(columns, rows),
                "business_explanation": (
                    f"Computed directly from {len(rows)} SQL result row(s) in MySQL."
                ),
                "follow_up_questions": [
                    "Show the top 5 results",
                    "Compare across categories or regions",
                ],
            }

    @staticmethod
    def _fallback_direct_answer(columns: list[str], rows: list[dict[str, Any]]) -> str:
        if len(rows) == 1:
            pairs = [f"{k}: {v}" for k, v in rows[0].items()]
            return "Result: " + ", ".join(pairs) + "."
        first_row = ", ".join(f"{k}={rows[0].get(k)}" for k in columns[:3])
        return f"Returned {len(rows)} rows. Top row: {first_row}."
