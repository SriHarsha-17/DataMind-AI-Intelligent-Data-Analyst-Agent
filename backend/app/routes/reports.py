import csv
import io
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import CsvExportRequest, ReportCreateRequest, ReportOut
from app.services import report_service
from app.tools.data_tools import sanitize_identifier

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.post("/generate", response_model=ReportOut, status_code=201)
def generate_report(payload: ReportCreateRequest, db: Session = Depends(get_db)):
    return report_service.generate_pdf_report(
        db=db,
        dataset_id=payload.dataset_id,
        analysis_id=payload.analysis_id,
        title=payload.title,
    )


@router.get("", response_model=list[ReportOut])
def list_reports(
    dataset_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    return report_service.list_reports(db, dataset_id=dataset_id)


@router.get("/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)):
    report = report_service.get_report_or_404(db, report_id)
    path = Path(report.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Generated PDF file is missing on disk.")
    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=path.name,
    )


@router.post("/export-csv")
def export_csv(payload: CsvExportRequest):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=payload.columns, extrasaction="ignore")
    writer.writeheader()
    for row in payload.rows:
        writer.writerow(row)
    safe_name = sanitize_identifier(payload.filename.replace(".csv", ""), fallback="results", max_len=40)
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
    )
