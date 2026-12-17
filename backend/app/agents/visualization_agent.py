from typing import Any
from app.tools.chart_tools import build_chart_config


class VisualizationAgent:
    """
    Agent 3: Selects an appropriate visualization and produces structured chart config
    using deterministic rules over actual SQL results.
    """

    def generate_chart(
        self,
        question: str,
        columns: list[str],
        rows: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return build_chart_config(question=question, columns=columns, rows=rows)
