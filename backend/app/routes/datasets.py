from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    CleaningPreviewResponse,
    CleaningRequest,
    DatasetDetailOut,
    DatasetEDAResponse,
    DatasetOut,
    DatasetPreviewResponse,
    DatasetRenameRequest,
)
from app.services import dataset_service

router = APIRouter(prefix="/api/datasets", tags=["Datasets"])


@router.post("/upload", response_model=DatasetOut, status_code=201)
async def upload_dataset(
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    content = await file.read()
    return dataset_service.ingest_dataset(
        db=db,
        filename=file.filename or "dataset.csv",
        file_bytes=content,
        dataset_name=name,
    )


@router.get("", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    return dataset_service.list_datasets(db)


@router.get("/{dataset_id}", response_model=DatasetDetailOut)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    return dataset_service.get_dataset_or_404(db, dataset_id)


@router.patch("/{dataset_id}", response_model=DatasetOut)
def rename_dataset(
    dataset_id: int,
    payload: DatasetRenameRequest,
    db: Session = Depends(get_db),
):
    return dataset_service.rename_dataset(db, dataset_id, payload.name)


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db)):
    dataset_service.delete_dataset(db, dataset_id)
    return {"message": f"Dataset {dataset_id} deleted successfully."}


@router.get("/{dataset_id}/preview", response_model=DatasetPreviewResponse)
def preview_dataset(
    dataset_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return dataset_service.preview_dataset(db, dataset_id, page=page, page_size=page_size)


@router.get("/{dataset_id}/download")
def download_dataset(dataset_id: int, db: Session = Depends(get_db)):
    filename, csv_bytes = dataset_service.export_dataset_csv(db, dataset_id)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{dataset_id}/eda", response_model=DatasetEDAResponse)
def get_dataset_eda(
    dataset_id: int,
    recompute: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    return dataset_service.get_dataset_eda(db, dataset_id, recompute=recompute)


@router.post("/{dataset_id}/analyze", response_model=DatasetEDAResponse)
def analyze_dataset_eda(dataset_id: int, db: Session = Depends(get_db)):
    return dataset_service.get_dataset_eda(db, dataset_id, recompute=True)


@router.post("/{dataset_id}/clean", response_model=CleaningPreviewResponse)
def clean_dataset(
    dataset_id: int,
    payload: CleaningRequest,
    db: Session = Depends(get_db),
):
    return dataset_service.preview_or_apply_cleaning(db, dataset_id, payload)
