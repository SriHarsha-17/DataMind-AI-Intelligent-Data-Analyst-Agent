import io
import re
from typing import Any
import numpy as np
import pandas as pd

MYSQL_RESERVED_WORDS = {
    "select", "from", "where", "group", "order", "by", "having", "limit",
    "table", "index", "key", "primary", "foreign", "values", "date", "time",
    "year", "month", "day", "user", "database", "schema", "column", "row",
    "rows", "count", "sum", "avg", "min", "max", "as", "join", "on", "in",
    "is", "not", "null", "and", "or", "like", "between", "distinct", "union",
    "create", "drop", "alter", "insert", "update", "delete", "truncate",
}


def sanitize_identifier(raw_name: str, fallback: str = "col", max_len: int = 55) -> str:
    """Convert any filename or column header into a safe lowercase MySQL identifier."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", str(raw_name).strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"{fallback}_{cleaned}"
    if cleaned in MYSQL_RESERVED_WORDS:
        cleaned = f"{cleaned}_col"
    return cleaned[:max_len]


def sanitize_columns(columns: list[Any]) -> tuple[list[str], dict[str, str]]:
    """Return deduplicated safe column names and mapping {safe_name: original_name}."""
    seen: dict[str, int] = {}
    safe_cols: list[str] = []
    mapping: dict[str, str] = {}

    for idx, orig in enumerate(columns):
        orig_str = str(orig).strip() or f"column_{idx + 1}"
        base = sanitize_identifier(orig_str, fallback=f"col_{idx + 1}")
        if base in seen:
            seen[base] += 1
            candidate = f"{base[:48]}_{seen[base]}"
        else:
            seen[base] = 0
            candidate = base
        safe_cols.append(candidate)
        mapping[candidate] = orig_str

    return safe_cols, mapping


def validate_upload_file(filename: str, size_bytes: int, max_size_mb: int) -> str:
    """Validate uploaded file extension and size; returns normalized extension."""
    if not filename:
        raise ValueError("Uploaded file must have a valid filename.")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {"csv", "xlsx", "xls"}:
        raise ValueError("Unsupported file format. Please upload a CSV or Excel (.xlsx/.xls) file.")
    max_bytes = max_size_mb * 1024 * 1024
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_size_mb} MB.")
    return ext


def load_dataframe_from_bytes(file_bytes: bytes, file_ext: str) -> pd.DataFrame:
    """Read CSV or Excel bytes into a Pandas DataFrame."""
    buffer = io.BytesIO(file_bytes)
    if file_ext == "csv":
        try:
            df = pd.read_csv(buffer, encoding="utf-8")
        except UnicodeDecodeError:
            buffer.seek(0)
            df = pd.read_csv(buffer, encoding="latin-1")
    elif file_ext in {"xlsx", "xls"}:
        df = pd.read_excel(buffer)
    else:
        raise ValueError(f"Unsupported file extension: {file_ext}")

    if df.empty or len(df.columns) == 0:
        raise ValueError("The uploaded dataset contains no rows or columns.")
    return df


def _try_parse_datetime_series(series: pd.Series) -> pd.Series | None:
    """Attempt to parse an object/string series as dates if >=80% non-null values parse cleanly."""
    non_null = series.dropna()
    if non_null.empty:
        return None
    sample = non_null.astype(str).head(200)
    # Require at least one date separator (- or /) so plain numbers aren't parsed as dates
    if not sample.str.contains(r"[-/]").any():
        return None
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    non_null_count = int(non_null.shape[0])
    parsed_count = int(parsed.notna().sum())
    if non_null_count > 0 and (parsed_count / non_null_count) >= 0.85:
        return parsed
    return None


def prepare_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Sanitize column names, detect datetime columns, and produce column metadata."""
    safe_cols, orig_map = sanitize_columns(list(df.columns))
    clean_df = df.copy()
    clean_df.columns = safe_cols

    # Drop completely empty unnamed columns if any exist alongside real data
    columns_meta: list[dict[str, Any]] = []

    for col in clean_df.columns:
        series = clean_df[col]
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            parsed_dt = _try_parse_datetime_series(series)
            if parsed_dt is not None:
                clean_df[col] = parsed_dt
                series = clean_df[col]

        mysql_type, semantic_type = infer_column_types(series)
        missing_count = int(series.isna().sum())
        unique_count = int(series.nunique(dropna=True))

        samples_raw = series.dropna().head(3).tolist()
        samples = [_serialize_scalar(v) for v in samples_raw]

        columns_meta.append(
            {
                "name": col,
                "original_name": orig_map[col],
                "pandas_dtype": str(series.dtype),
                "mysql_type": mysql_type,
                "semantic_type": semantic_type,
                "missing_count": missing_count,
                "unique_count": unique_count,
                "sample_values": samples,
            }
        )

    return clean_df, columns_meta


def infer_column_types(series: pd.Series) -> tuple[str, str]:
    """Return (mysql_column_type, semantic_type) for a Pandas Series."""
    if pd.api.types.is_bool_dtype(series):
        return "TINYINT(1)", "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "BIGINT", "numeric"
    if pd.api.types.is_float_dtype(series):
        # Check if float only because of NaNs in an integer-like column
        non_null = series.dropna()
        if not non_null.empty and (non_null % 1 == 0).all() and non_null.abs().max() < 2_000_000_000:
            return "DOUBLE", "numeric"
        return "DOUBLE", "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        non_null = series.dropna()
        if not non_null.empty and (non_null.dt.hour == 0).all() and (non_null.dt.minute == 0).all():
            return "DATE", "datetime"
        return "DATETIME", "datetime"

    non_null = series.dropna().astype(str)
    max_len = int(non_null.str.len().max()) if not non_null.empty else 0
    unique_count = int(non_null.nunique()) if not non_null.empty else 0
    total_count = int(len(non_null))

    if max_len > 255:
        return "TEXT", "text"
    if unique_count <= 50 or (total_count > 0 and unique_count / total_count <= 0.35):
        return "VARCHAR(255)", "categorical"
    return "VARCHAR(255)", "text"


def _serialize_scalar(val: Any) -> Any:
    """Convert numpy/pandas scalars into JSON-serializable Python primitives."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    if pd.isna(val):
        return None
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return round(float(val), 4)
    if isinstance(val, (pd.Timestamp,)):
        return val.strftime("%Y-%m-%d") if (val.hour == 0 and val.minute == 0 and val.second == 0) else val.isoformat()
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return val


def profile_dataframe(df: pd.DataFrame, columns_meta: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute comprehensive deterministic EDA statistics for a DataFrame."""
    row_count = int(len(df))
    column_count = int(len(df.columns))
    missing_count = int(df.isna().sum().sum())
    duplicate_count = int(df.duplicated().sum())

    overview = {
        "total_records": row_count,
        "total_columns": column_count,
        "missing_values": missing_count,
        "duplicate_records": duplicate_count,
        "completeness_pct": round(((row_count * column_count - missing_count) / max(row_count * column_count, 1)) * 100, 2),
    }

    numerical_stats: list[dict[str, Any]] = []
    categorical_stats: list[dict[str, Any]] = []
    distributions: list[dict[str, Any]] = []
    missing_by_column: list[dict[str, Any]] = []

    numeric_cols: list[str] = []

    for meta in columns_meta:
        col = meta["name"]
        series = df[col]
        col_missing = int(series.isna().sum())
        missing_by_column.append(
            {
                "column": col,
                "missing_count": col_missing,
                "missing_pct": round((col_missing / max(row_count, 1)) * 100, 2),
            }
        )

        if meta["semantic_type"] == "numeric" and pd.api.types.is_numeric_dtype(series):
            numeric_cols.append(col)
            clean_s = series.dropna().astype(float)
            if not clean_s.empty:
                numerical_stats.append(
                    {
                        "column": col,
                        "count": int(clean_s.count()),
                        "mean": round(float(clean_s.mean()), 4),
                        "median": round(float(clean_s.median()), 4),
                        "min": round(float(clean_s.min()), 4),
                        "max": round(float(clean_s.max()), 4),
                        "std": round(float(clean_s.std(ddof=1)) if len(clean_s) > 1 else 0.0, 4),
                    }
                )
                counts, bin_edges = np.histogram(clean_s, bins=min(10, max(3, int(clean_s.nunique()))))
                bins_data = []
                for idx in range(len(counts)):
                    bins_data.append(
                        {
                            "range": f"{round(float(bin_edges[idx]), 2)}-{round(float(bin_edges[idx + 1]), 2)}",
                            "count": int(counts[idx]),
                        }
                    )
                distributions.append(
                    {"column": col, "type": "numeric", "bins": bins_data}
                )

        elif meta["semantic_type"] in {"categorical", "boolean"}:
            vc = series.dropna().astype(str).value_counts().head(10)
            freq_list = [{"value": str(k), "count": int(v)} for k, v in vc.items()]
            categorical_stats.append(
                {
                    "column": col,
                    "unique_count": int(series.nunique(dropna=True)),
                    "top_values": freq_list,
                }
            )
            if freq_list:
                distributions.append(
                    {"column": col, "type": "categorical", "bins": freq_list[:8]}
                )

    # Correlation analysis across numeric columns
    correlations: dict[str, Any] = {"columns": [], "matrix": [], "strong_pairs": []}
    if len(numeric_cols) >= 2:
        corr_df = df[numeric_cols].corr(numeric_only=True).fillna(0.0).round(4)
        correlations["columns"] = numeric_cols
        matrix_rows = []
        strong_pairs = []
        for i, col_a in enumerate(numeric_cols):
            row_dict = {"column": col_a}
            for j, col_b in enumerate(numeric_cols):
                val = float(corr_df.loc[col_a, col_b])
                row_dict[col_b] = val
                if j > i and abs(val) >= 0.5:
                    strong_pairs.append(
                        {
                            "col_a": col_a,
                            "col_b": col_b,
                            "correlation": val,
                            "strength": "strong positive" if val > 0 else "strong negative",
                        }
                    )
            matrix_rows.append(row_dict)
        correlations["matrix"] = matrix_rows
        correlations["strong_pairs"] = sorted(
            strong_pairs, key=lambda x: abs(x["correlation"]), reverse=True
        )[:8]

    summary_findings = generate_eda_findings(overview, numerical_stats, categorical_stats, correlations)

    return {
        "overview": overview,
        "numerical_stats": numerical_stats,
        "categorical_stats": categorical_stats,
        "missing_by_column": missing_by_column,
        "correlations": correlations,
        "distributions": distributions,
        "summary_findings": summary_findings,
    }


def generate_eda_findings(
    overview: dict[str, Any],
    numerical_stats: list[dict[str, Any]],
    categorical_stats: list[dict[str, Any]],
    correlations: dict[str, Any],
) -> list[str]:
    """Generate deterministic, verified bullet insights from computed EDA stats."""
    findings: list[str] = [
        (
            f"The dataset contains {overview['total_records']:,} records across "
            f"{overview['total_columns']} columns with {overview['completeness_pct']}% overall completeness."
        )
    ]
    if overview["missing_values"] > 0 or overview["duplicate_records"] > 0:
        findings.append(
            f"Data quality check detected {overview['missing_values']:,} missing cells and "
            f"{overview['duplicate_records']:,} duplicate rows that can be cleaned."
        )
    else:
        findings.append("No missing values or duplicate rows were detected in the dataset.")

    for stat in numerical_stats[:3]:
        findings.append(
            f"Column '{stat['column']}' averages {stat['mean']:,.2f} (median {stat['median']:,.2f}), "
            f"ranging from {stat['min']:,.2f} to {stat['max']:,.2f}."
        )

    for cat in categorical_stats[:2]:
        if cat["top_values"]:
            top = cat["top_values"][0]
            findings.append(
                f"In '{cat['column']}' ({cat['unique_count']} unique values), "
                f"'{top['value']}' appears most frequently ({top['count']:,} records)."
            )

    for pair in correlations.get("strong_pairs", [])[:2]:
        findings.append(
            f"'{pair['col_a']}' and '{pair['col_b']}' show a {pair['strength']} "
            f"correlation (r = {pair['correlation']:.2f})."
        )

    return findings


def detect_cleaning_recommendations(df: pd.DataFrame) -> list[str]:
    """Inspect a DataFrame and recommend concrete Pandas cleaning steps."""
    recs: list[str] = []
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        recs.append(f"Remove {dup_count} duplicate record(s).")

    for col in df.columns:
        nulls = int(df[col].isna().sum())
        if nulls > 0:
            if pd.api.types.is_numeric_dtype(df[col]):
                recs.append(f"Fill {nulls} missing numeric value(s) in '{col}' using mean or median.")
            elif not pd.api.types.is_datetime64_any_dtype(df[col]):
                recs.append(f"Fill {nulls} missing categorical value(s) in '{col}' using mode.")

        if pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col]):
            sample = df[col].dropna().astype(str)
            has_ws = (sample != sample.str.strip()).any()
            if has_ws:
                recs.append(f"Trim leading/trailing whitespace in '{col}'.")

    if not recs:
        recs.append("Dataset appears clean; no urgent cleaning operations detected.")
    return recs


def apply_cleaning_operations(
    df: pd.DataFrame,
    remove_duplicates: bool = False,
    numeric_fill_strategy: str | None = None,
    categorical_fill_strategy: str | None = None,
    trim_whitespace: bool = False,
    type_conversions: dict[str, str] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply requested cleaning steps on a copy of df and return (cleaned_df, summary)."""
    cleaned = df.copy()
    applied_steps: list[str] = []

    if trim_whitespace:
        trimmed_cols = 0
        for col in cleaned.columns:
            if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
                cleaned[col] = cleaned[col].apply(
                    lambda v: v.strip() if isinstance(v, str) else v
                )
                trimmed_cols += 1
        applied_steps.append(f"Trimmed whitespace across {trimmed_cols} text column(s).")

    if remove_duplicates:
        before = len(cleaned)
        cleaned = cleaned.drop_duplicates().reset_index(drop=True)
        removed = before - len(cleaned)
        applied_steps.append(f"Removed {removed} duplicate row(s).")

    if numeric_fill_strategy in {"mean", "median"}:
        filled_cols = []
        for col in cleaned.columns:
            if pd.api.types.is_numeric_dtype(cleaned[col]) and cleaned[col].isna().any():
                fill_val = (
                    float(cleaned[col].mean())
                    if numeric_fill_strategy == "mean"
                    else float(cleaned[col].median())
                )
                if pd.api.types.is_integer_dtype(cleaned[col]):
                    fill_val = int(round(fill_val))
                cleaned[col] = cleaned[col].fillna(fill_val)
                filled_cols.append(col)
        if filled_cols:
            applied_steps.append(
                f"Filled missing numeric values using {numeric_fill_strategy} in: {', '.join(filled_cols)}."
            )

    if categorical_fill_strategy == "mode":
        filled_cols = []
        for col in cleaned.columns:
            if (
                not pd.api.types.is_numeric_dtype(cleaned[col])
                and not pd.api.types.is_datetime64_any_dtype(cleaned[col])
                and cleaned[col].isna().any()
            ):
                modes = cleaned[col].dropna().mode()
                if not modes.empty:
                    cleaned[col] = cleaned[col].fillna(modes.iloc[0])
                    filled_cols.append(col)
        if filled_cols:
            applied_steps.append(
                f"Filled missing categorical values using mode in: {', '.join(filled_cols)}."
            )

    if type_conversions:
        for col, target_type in type_conversions.items():
            if col not in cleaned.columns or not target_type:
                continue
            try:
                if target_type == "int":
                    cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").round().astype("Int64")
                elif target_type == "float":
                    cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").astype(float)
                elif target_type == "str":
                    cleaned[col] = cleaned[col].astype(str)
                elif target_type == "datetime":
                    cleaned[col] = pd.to_datetime(cleaned[col], errors="coerce")
                applied_steps.append(f"Converted '{col}' to {target_type}.")
            except Exception as exc:
                applied_steps.append(f"Skipped conversion of '{col}' to {target_type}: {exc}")

    return cleaned, {"steps": applied_steps}
