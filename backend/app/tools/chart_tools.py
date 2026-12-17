from typing import Any


def _is_numeric(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _detect_column_roles(columns: list[str], rows: list[dict[str, Any]]) -> tuple[list[str], list[str], list[str]]:
    """Split result columns into (date_cols, category_cols, numeric_cols)."""
    date_cols: list[str] = []
    category_cols: list[str] = []
    numeric_cols: list[str] = []

    for col in columns:
        sample_vals = [r.get(col) for r in rows[:20] if r.get(col) is not None]
        if not sample_vals:
            continue
        if all(_is_numeric(v) for v in sample_vals):
            # Treat year-like single integer columns with 'year'/'month'/'date' in name carefully
            low = col.lower()
            if any(tok in low for tok in ("month", "year", "date", "quarter", "week")) and len(rows) > 1:
                date_cols.append(col)
            else:
                numeric_cols.append(col)
        else:
            low = col.lower()
            if any(tok in low for tok in ("date", "month", "year", "day", "week", "quarter")):
                date_cols.append(col)
            else:
                category_cols.append(col)

    return date_cols, category_cols, numeric_cols


def build_chart_config(
    question: str,
    columns: list[str],
    rows: list[dict[str, Any]],
    preferred_chart_type: str | None = None,
    chart_title: str | None = None,
) -> dict[str, Any]:
    """
    Deterministic rule-based chart generator using actual SQL results.
    Supports: bar, line, pie, donut, scatter, kpi, none.
    """
    if not rows or not columns:
        return {
            "chart_type": "none",
            "title": chart_title or "No chartable data",
            "x_key": None,
            "y_keys": [],
            "data": [],
            "kpi_items": [],
        }

    q_lower = question.lower()
    date_cols, category_cols, numeric_cols = _detect_column_roles(columns, rows)

    # Single-row aggregate -> KPI card
    if len(rows) == 1 and numeric_cols:
        kpi_items = []
        row = rows[0]
        for col in columns:
            val = row.get(col)
            kpi_items.append({"label": col.replace("_", " ").title(), "value": val})
        return {
            "chart_type": "kpi",
            "title": chart_title or "Key Metrics",
            "x_key": None,
            "y_keys": numeric_cols,
            "data": rows,
            "kpi_items": kpi_items,
        }

    # Cannot chart without at least one numeric column
    if not numeric_cols:
        return {
            "chart_type": "none",
            "title": chart_title or "Tabular Result",
            "x_key": None,
            "y_keys": [],
            "data": [],
            "kpi_items": [],
        }

    # Choose chart type deterministically with safe overrides from user intent
    chart_type = "bar"
    if preferred_chart_type in {"bar", "line", "pie", "donut", "scatter"}:
        chart_type = preferred_chart_type

    if "donut" in q_lower:
        chart_type = "donut"
    elif "pie" in q_lower:
        chart_type = "pie"
    elif "scatter" in q_lower or "correlation" in q_lower:
        chart_type = "scatter"
    elif any(w in q_lower for w in ("trend", "monthly", "over time", "timeline", "by month", "by date")):
        chart_type = "line"
    elif "bar" in q_lower:
        chart_type = "bar"
    elif date_cols and not category_cols:
        chart_type = "line"

    # Scatter plot needs 2 numeric columns
    if chart_type == "scatter":
        if len(numeric_cols) >= 2:
            return {
                "chart_type": "scatter",
                "title": chart_title or f"{numeric_cols[0]} vs {numeric_cols[1]}",
                "x_key": numeric_cols[0],
                "y_keys": [numeric_cols[1]],
                "data": rows[:200],
                "kpi_items": [],
            }
        chart_type = "bar"

    # Pie / Donut work best for <= 10 slices with 1 category and 1 numeric value
    x_candidates = date_cols + category_cols
    if chart_type in {"pie", "donut"}:
        if x_candidates and len(rows) <= 12:
            return {
                "chart_type": chart_type,
                "title": chart_title or f"{numeric_cols[0].replace('_', ' ').title()} Distribution",
                "x_key": x_candidates[0],
                "y_keys": [numeric_cols[0]],
                "data": rows,
                "kpi_items": [],
            }
        chart_type = "bar"

    if chart_type == "line":
        x_key = date_cols[0] if date_cols else (category_cols[0] if category_cols else columns[0])
        return {
            "chart_type": "line",
            "title": chart_title or f"{', '.join(numeric_cols[:2]).replace('_', ' ').title()} Trend",
            "x_key": x_key,
            "y_keys": numeric_cols[:3],
            "data": rows[:100],
            "kpi_items": [],
        }

    # Default: bar chart
    x_key = x_candidates[0] if x_candidates else columns[0]
    return {
        "chart_type": "bar",
        "title": chart_title or f"{numeric_cols[0].replace('_', ' ').title()} by {x_key.replace('_', ' ').title()}",
        "x_key": x_key,
        "y_keys": numeric_cols[:3],
        "data": rows[:30],
        "kpi_items": [],
    }
