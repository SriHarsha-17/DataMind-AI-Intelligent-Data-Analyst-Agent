import io
import pandas as pd
import pytest

from app.tools.data_tools import (
    apply_cleaning_operations,
    load_dataframe_from_bytes,
    prepare_dataframe,
    profile_dataframe,
    sanitize_columns,
    sanitize_identifier,
    validate_upload_file,
)


def test_validate_upload_file():
    assert validate_upload_file("sales.csv", 1024, 20) == "csv"
    assert validate_upload_file("sales.xlsx", 1024, 20) == "xlsx"
    with pytest.raises(ValueError):
        validate_upload_file("malware.exe", 100, 20)
    with pytest.raises(ValueError):
        validate_upload_file("huge.csv", 25 * 1024 * 1024, 20)
    with pytest.raises(ValueError):
        validate_upload_file("empty.csv", 0, 20)


def test_sanitize_identifier_and_columns():
    assert sanitize_identifier("Order Date ($)") == "order_date"
    assert sanitize_identifier("select") == "select_col"
    assert sanitize_identifier("123_sales") == "col_123_sales"

    cols, mapping = sanitize_columns(["Revenue ($)", "Revenue ($)", "Order"])
    assert cols == ["revenue", "revenue_1", "order_col"]
    assert mapping["revenue"] == "Revenue ($)"


def test_csv_load_profile_and_cleaning():
    csv_text = (
        "order_id,order_date,region,quantity,revenue\n"
        "1,2025-01-01, North ,2,100.0\n"
        "1,2025-01-01, North ,2,100.0\n"
        "2,2025-01-02,,4,200.0\n"
        "3,2025-01-03,South,,150.0\n"
    )
    raw_df = load_dataframe_from_bytes(csv_text.encode("utf-8"), "csv")
    clean_df, meta = prepare_dataframe(raw_df)
    profile = profile_dataframe(clean_df, meta)

    assert profile["overview"]["total_records"] == 4
    assert profile["overview"]["duplicate_records"] == 1
    assert profile["overview"]["missing_values"] == 2
    assert any(s["column"] == "revenue" and s["mean"] == 137.5 for s in profile["numerical_stats"])

    cleaned, summary = apply_cleaning_operations(
        clean_df,
        remove_duplicates=True,
        numeric_fill_strategy="median",
        categorical_fill_strategy="mode",
        trim_whitespace=True,
    )
    assert len(cleaned) == 3
    assert int(cleaned.isna().sum().sum()) == 0
    assert cleaned.loc[0, "region"] == "North"
    assert len(summary["steps"]) >= 3


def test_excel_upload_parsing():
    df = pd.DataFrame({"product": ["A", "B"], "sales": [10.5, 20.0]})
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    loaded = load_dataframe_from_bytes(buf.getvalue(), "xlsx")
    assert list(loaded.columns) == ["product", "sales"]
    assert len(loaded) == 2
