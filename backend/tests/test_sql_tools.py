import pytest

from app.tools.sql_tools import (
    SQLValidationError,
    compute_numeric_summary,
    validate_sql_query,
)


ALLOWED_TABLE = "ds_1_v1_retail_sales"


def test_valid_select_queries():
    sql1 = f"SELECT region, SUM(revenue) AS total_rev FROM {ALLOWED_TABLE} GROUP BY region ORDER BY total_rev DESC"
    out1 = validate_sql_query(sql1, ALLOWED_TABLE, max_rows=1000)
    assert "LIMIT 1000" in out1.upper()

    sql2 = (
        f"WITH monthly AS (SELECT DATE_FORMAT(order_date, '%Y-%m') AS m, SUM(profit) AS p "
        f"FROM {ALLOWED_TABLE} GROUP BY m) SELECT m, p FROM monthly ORDER BY m LIMIT 12"
    )
    out2 = validate_sql_query(sql2, ALLOWED_TABLE, max_rows=1000)
    assert "LIMIT 12" in out2.upper()


@pytest.mark.parametrize(
    "bad_sql",
    [
        f"INSERT INTO {ALLOWED_TABLE} (region) VALUES ('North')",
        f"UPDATE {ALLOWED_TABLE} SET revenue = 0",
        f"DELETE FROM {ALLOWED_TABLE}",
        f"DROP TABLE {ALLOWED_TABLE}",
        f"ALTER TABLE {ALLOWED_TABLE} ADD COLUMN hack INT",
        f"TRUNCATE TABLE {ALLOWED_TABLE}",
        f"SELECT * FROM {ALLOWED_TABLE}; DROP TABLE {ALLOWED_TABLE}",
        "SELECT * FROM datasets",
        "SELECT * FROM conversations",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM ds_2_v1_other_table",
        f"SELECT SLEEP(5) FROM {ALLOWED_TABLE}",
        f"SELECT USER(), VERSION() FROM {ALLOWED_TABLE}",
        f"SELECT * FROM {ALLOWED_TABLE} INTO OUTFILE '/tmp/out.txt'",
    ],
)
def test_forbidden_sql_blocked(bad_sql):
    with pytest.raises(SQLValidationError):
        validate_sql_query(bad_sql, ALLOWED_TABLE, max_rows=1000)


def test_limit_is_capped():
    sql = f"SELECT * FROM {ALLOWED_TABLE} LIMIT 50000"
    validated = validate_sql_query(sql, ALLOWED_TABLE, max_rows=1000)
    assert "LIMIT 1000" in validated.upper()


def test_compute_numeric_summary():
    cols = ["region", "revenue"]
    rows = [{"region": "North", "revenue": 100.0}, {"region": "South", "revenue": 200.0}]
    summary = compute_numeric_summary(cols, rows)
    assert summary["row_count"] == 2
    assert summary["metrics"]["revenue"]["sum"] == 300.0
    assert summary["metrics"]["revenue"]["avg"] == 150.0
    assert summary["metrics"]["revenue"]["min"] == 100.0
    assert summary["metrics"]["revenue"]["max"] == 200.0
