import io
import math
from typing import Any
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.config import get_settings
from app.database import get_app_engine
from app.models import Dataset, DatasetVersion
from app.schemas import CleaningRequest
from app.tools.data_tools import (
    _serialize_scalar,
    apply_cleaning_operations,
    detect_cleaning_recommendations,
    load_dataframe_from_bytes,
    prepare_dataframe,
    profile_dataframe,
    sanitize_identifier,
    validate_upload_file,
)


def _create_and_populate_table(
    table_name: str,
    df: pd.DataFrame,
    columns_meta: list[dict[str, Any]],
) -> None:
    """Create a dedicated MySQL table for a dataset version and batch-insert all rows."""
    settings = get_settings()
    engine = get_app_engine()

    col_defs = ["`_row_id` BIGINT AUTO_INCREMENT PRIMARY KEY"]
    col_names = []
    for meta in columns_meta:
        col_name = meta["name"]
        mysql_type = meta["mysql_type"]
        col_names.append(col_name)
        col_defs.append(f"`{col_name}` {mysql_type} NULL")

    create_sql = f"CREATE TABLE `{table_name}` ({', '.join(col_defs)}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
    quoted_cols = ", ".join(f"`{c}`" for c in col_names)
    placeholders = ", ".join(f":{c}" for c in col_names)
    insert_sql = f"INSERT INTO `{table_name}` ({quoted_cols}) VALUES ({placeholders})"

    records: list[dict[str, Any]] = []
    for row_tuple in df[col_names].itertuples(index=False, name=None):
        rec: dict[str, Any] = {}
        for c, val in zip(col_names, row_tuple):
            if val is None or pd.isna(val):
                rec[c] = None
            elif isinstance(val, pd.Timestamp):
                rec[c] = val.strftime("%Y-%m-%d %H:%M:%S")
            else:
                rec[c] = _serialize_scalar(val)
        records.append(rec)

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS `{table_name}`"))
        conn.execute(text(create_sql))
        batch_size = 500
        for i in range(0, len(records), batch_size):
            conn.execute(text(insert_sql), records[i : i + batch_size])

        # Grant SELECT on this dataset table to the dedicated read-only user
        if settings.MYSQL_READONLY_USER:
            try:
                grant_sql = (
                    f"GRANT SELECT ON `{settings.MYSQL_DATABASE}`.`{table_name}` "
                    f"TO '{settings.MYSQL_READONLY_USER}'@'localhost'"
                )
                conn.execute(text(grant_sql))
            except Exception:
                # Non-fatal if read-only user already has schema-level SELECT or lacks GRANT OPTION
                pass


def _load_table_as_dataframe(table_name: str, columns_meta: list[dict[str, Any]]) -> pd.DataFrame:
    """Load an existing MySQL dataset table into Pandas (excluding internal _row_id)."""
    engine = get_app_engine()
    col_names = [c["name"] for c in columns_meta]
    quoted = ", ".join(f"`{c}`" for c in col_names)
    with engine.connect() as conn:
        result = conn.execute(text(f"SELECT {quoted} FROM `{table_name}`"))
        rows = result.fetchall()
    df = pd.DataFrame(rows, columns=col_names)
    for meta in columns_meta:
        col = meta["name"]
        if meta["semantic_type"] == "datetime":
            df[col] = pd.to_datetime(df[col], errors="coerce")
        elif meta["semantic_type"] == "numeric":
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def ingest_dataset(
    db: Session,
    filename: str,
    file_bytes: bytes,
    dataset_name: str | None = None,
) -> Dataset:
    """Validate, profile, persist metadata, and populate MySQL data table for an upload."""
    settings = get_settings()
    try:
        file_ext = validate_upload_file(filename, len(file_bytes), settings.MAX_UPLOAD_SIZE_MB)
        raw_df = load_dataframe_from_bytes(file_bytes, file_ext)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    clean_df, columns_meta = prepare_dataframe(raw_df)
    profile = profile_dataframe(clean_df, columns_meta)
    overview = profile["overview"]

    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    display_name = (dataset_name or stem).strip()[:255] or "Uploaded Dataset"
    slug = sanitize_identifier(stem, fallback="dataset", max_len=28)

    dataset = Dataset(
        name=display_name,
        original_filename=filename[:255],
        file_type=file_ext,
        active_table_name="pending",
        active_version=1,
        row_count=overview["total_records"],
        column_count=overview["total_columns"],
        missing_count=overview["missing_values"],
        duplicate_count=overview["duplicate_records"],
        columns_json=columns_meta,
        profile_json=profile,
    )
    db.add(dataset)
    db.flush()

    table_name = f"ds_{dataset.id}_v1_{slug}"[:60]
    _create_and_populate_table(table_name, clean_df, columns_meta)

    dataset.active_table_name = table_name
    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        table_name=table_name,
        is_original=True,
        cleaning_summary=None,
        row_count=overview["total_records"],
        column_count=overview["total_columns"],
        missing_count=overview["missing_values"],
        duplicate_count=overview["duplicate_records"],
        columns_json=columns_meta,
    )
    db.add(version)
    db.commit()
    db.refresh(dataset)
    return dataset


def get_dataset_or_404(db: Session, dataset_id: int) -> Dataset:
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail=f"Dataset {dataset_id} not found.")
    return dataset


def list_datasets(db: Session) -> list[Dataset]:
    return db.query(Dataset).order_by(Dataset.created_at.desc()).all()


def rename_dataset(db: Session, dataset_id: int, new_name: str) -> Dataset:
    dataset = get_dataset_or_404(db, dataset_id)
    dataset.name = new_name.strip()
    db.commit()
    db.refresh(dataset)
    return dataset


def delete_dataset(db: Session, dataset_id: int) -> None:
    dataset = get_dataset_or_404(db, dataset_id)
    engine = get_app_engine()
    table_names = [v.table_name for v in dataset.versions]
    if dataset.active_table_name and dataset.active_table_name not in table_names:
        table_names.append(dataset.active_table_name)

    with engine.begin() as conn:
        for tbl in table_names:
            conn.execute(text(f"DROP TABLE IF EXISTS `{tbl}`"))

    db.delete(dataset)
    db.commit()


def preview_dataset(db: Session, dataset_id: int, page: int = 1, page_size: int = 50) -> dict[str, Any]:
    dataset = get_dataset_or_404(db, dataset_id)
    page = max(1, page)
    page_size = min(max(1, page_size), 200)
    offset = (page - 1) * page_size

    col_names = [c["name"] for c in dataset.columns_json]
    quoted_cols = ", ".join(f"`{c}`" for c in col_names)
    engine = get_app_engine()

    with engine.connect() as conn:
        total_rows = int(
            conn.execute(text(f"SELECT COUNT(*) FROM `{dataset.active_table_name}`")).scalar() or 0
        )
        res = conn.execute(
            text(
                f"SELECT {quoted_cols} FROM `{dataset.active_table_name}` "
                "ORDER BY `_row_id` ASC LIMIT :limit OFFSET :offset"
            ),
            {"limit": page_size, "offset": offset},
        )
        raw_rows = res.fetchall()

    rows = [
        {col: _serialize_scalar(val) for col, val in zip(col_names, row)}
        for row in raw_rows
    ]
    total_pages = max(1, math.ceil(total_rows / page_size))

    return {
        "dataset_id": dataset.id,
        "table_name": dataset.active_table_name,
        "page": page,
        "page_size": page_size,
        "total_rows": total_rows,
        "total_pages": total_pages,
        "columns": col_names,
        "rows": rows,
    }


def export_dataset_csv(db: Session, dataset_id: int) -> tuple[str, bytes]:
    dataset = get_dataset_or_404(db, dataset_id)
    df = _load_table_as_dataframe(dataset.active_table_name, dataset.columns_json)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    safe_name = sanitize_identifier(dataset.name, fallback="dataset", max_len=40)
    return f"{safe_name}_v{dataset.active_version}.csv", buf.getvalue().encode("utf-8")


def get_dataset_eda(db: Session, dataset_id: int, recompute: bool = False) -> dict[str, Any]:
    dataset = get_dataset_or_404(db, dataset_id)
    if dataset.profile_json and not recompute:
        profile = dataset.profile_json
    else:
        df = _load_table_as_dataframe(dataset.active_table_name, dataset.columns_json)
        profile = profile_dataframe(df, dataset.columns_json)
        dataset.profile_json = profile
        db.commit()

    return {
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        **profile,
    }


def preview_or_apply_cleaning(
    db: Session,
    dataset_id: int,
    req: CleaningRequest,
) -> dict[str, Any]:
    dataset = get_dataset_or_404(db, dataset_id)
    df = _load_table_as_dataframe(dataset.active_table_name, dataset.columns_json)

    original_stats = {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "missing_count": int(df.isna().sum().sum()),
        "duplicate_count": int(df.duplicated().sum()),
    }
    recommended = detect_cleaning_recommendations(df)

    cleaned_df, summary = apply_cleaning_operations(
        df,
        remove_duplicates=req.remove_duplicates,
        numeric_fill_strategy=req.numeric_fill_strategy,
        categorical_fill_strategy=req.categorical_fill_strategy,
        trim_whitespace=req.trim_whitespace,
        type_conversions=req.type_conversions,
    )

    proposed_stats = {
        "row_count": int(len(cleaned_df)),
        "column_count": int(len(cleaned_df.columns)),
        "missing_count": int(cleaned_df.isna().sum().sum()),
        "duplicate_count": int(cleaned_df.duplicated().sum()),
    }

    preview_rows = [
        {col: _serialize_scalar(row[col]) for col in cleaned_df.columns}
        for _, row in cleaned_df.head(20).iterrows()
    ]

    if not req.confirm_apply:
        return {
            "dataset_id": dataset.id,
            "original_stats": original_stats,
            "recommended_operations": recommended,
            "proposed_stats": proposed_stats,
            "preview_rows": preview_rows,
            "applied": False,
            "new_version": None,
        }

    # Persist new cleaned version while preserving original v1 table
    reprepared_df, new_columns_meta = prepare_dataframe(cleaned_df)
    new_profile = profile_dataframe(reprepared_df, new_columns_meta)
    next_version = dataset.active_version + 1
    slug = sanitize_identifier(dataset.name, fallback="dataset", max_len=24)
    new_table_name = f"ds_{dataset.id}_v{next_version}_{slug}"[:60]

    _create_and_populate_table(new_table_name, reprepared_df, new_columns_meta)

    version_obj = DatasetVersion(
        dataset_id=dataset.id,
        version_number=next_version,
        table_name=new_table_name,
        is_original=False,
        cleaning_summary=summary,
        row_count=proposed_stats["row_count"],
        column_count=proposed_stats["column_count"],
        missing_count=proposed_stats["missing_count"],
        duplicate_count=proposed_stats["duplicate_count"],
        columns_json=new_columns_meta,
    )
    db.add(version_obj)

    dataset.active_version = next_version
    dataset.active_table_name = new_table_name
    dataset.row_count = proposed_stats["row_count"]
    dataset.column_count = proposed_stats["column_count"]
    dataset.missing_count = proposed_stats["missing_count"]
    dataset.duplicate_count = proposed_stats["duplicate_count"]
    dataset.columns_json = new_columns_meta
    dataset.profile_json = new_profile

    db.commit()
    db.refresh(version_obj)

    return {
        "dataset_id": dataset.id,
        "original_stats": original_stats,
        "recommended_operations": recommended,
        "proposed_stats": proposed_stats,
        "preview_rows": preview_rows,
        "applied": True,
        "new_version": version_obj,
    }
