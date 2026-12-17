from app.tools.chart_tools import build_chart_config


def test_kpi_chart_for_single_row():
    cfg = build_chart_config(
        "What is total revenue?",
        ["total_revenue", "total_orders"],
        [{"total_revenue": 152340.5, "total_orders": 1000}],
    )
    assert cfg["chart_type"] == "kpi"
    assert len(cfg["kpi_items"]) == 2


def test_line_chart_for_monthly_trend():
    rows = [
        {"month": "2025-01", "revenue": 12000},
        {"month": "2025-02", "revenue": 15000},
    ]
    cfg = build_chart_config("Show monthly revenue trend", ["month", "revenue"], rows)
    assert cfg["chart_type"] == "line"
    assert cfg["x_key"] == "month"


def test_bar_chart_for_categories():
    rows = [
        {"region": "North", "sales": 40000},
        {"region": "South", "sales": 32000},
    ]
    cfg = build_chart_config("Compare sales across regions", ["region", "sales"], rows)
    assert cfg["chart_type"] == "bar"
    assert cfg["x_key"] == "region"


def test_donut_and_scatter():
    rows = [{"category": "A", "sales": 10}, {"category": "B", "sales": 20}]
    cfg_donut = build_chart_config("Show as donut chart", ["category", "sales"], rows)
    assert cfg_donut["chart_type"] == "donut"

    s_rows = [{"quantity": 2, "profit": 40}, {"quantity": 5, "profit": 95}]
    cfg_scatter = build_chart_config("Show scatter plot of quantity vs profit", ["quantity", "profit"], s_rows)
    assert cfg_scatter["chart_type"] == "scatter"
