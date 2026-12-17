from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AnalysisHistory, GeneratedReport, Message
from app.services.dataset_service import get_dataset_or_404
from app.tools.data_tools import sanitize_identifier


def generate_pdf_report(
    db: Session,
    dataset_id: int,
    analysis_id: int | None = None,
    title: str | None = None,
) -> GeneratedReport:
    """Create a downloadable PDF analysis report using ReportLab and record it in MySQL."""
    settings = get_settings()
    dataset = get_dataset_or_404(db, dataset_id)

    analysis: AnalysisHistory | None = None
    assistant_msg: Message | None = None
    if analysis_id is not None:
        analysis = (
            db.query(AnalysisHistory)
            .filter(AnalysisHistory.id == analysis_id, AnalysisHistory.dataset_id == dataset.id)
            .first()
        )
        if not analysis:
            raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found.")
        if analysis.conversation_id:
            assistant_msg = (
                db.query(Message)
                .filter(
                    Message.conversation_id == analysis.conversation_id,
                    Message.role == "assistant",
                    Message.sql_query == analysis.sql_query,
                )
                .order_by(Message.id.desc())
                .first()
            )
    else:
        analysis = (
            db.query(AnalysisHistory)
            .filter(AnalysisHistory.dataset_id == dataset.id, AnalysisHistory.status == "success")
            .order_by(AnalysisHistory.id.desc())
            .first()
        )
        if analysis and analysis.conversation_id:
            assistant_msg = (
                db.query(Message)
                .filter(
                    Message.conversation_id == analysis.conversation_id,
                    Message.role == "assistant",
                )
                .order_by(Message.id.desc())
                .first()
            )

    report_title = (title or f"DataMind AI Analysis Report — {dataset.name}")[:255]
    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_ds = sanitize_identifier(dataset.name, fallback="dataset", max_len=25)
    filename = f"report_{dataset.id}_{safe_ds}_{ts_slug}.pdf"
    file_path = settings.REPORTS_DIR / filename

    profile = dataset.profile_json or {}
    findings = profile.get("summary_findings") or []
    numerical_stats = profile.get("numerical_stats") or []

    insight_data: dict[str, Any] = (assistant_msg.insight_json or {}) if assistant_msg else {}
    result_preview: dict[str, Any] = (assistant_msg.result_preview_json or {}) if assistant_msg else {}

    _render_pdf(
        output_path=file_path,
        title=report_title,
        dataset_name=dataset.name,
        overview={
            "Total Rows": dataset.row_count,
            "Total Columns": dataset.column_count,
            "Missing Cells": dataset.missing_count,
            "Duplicate Rows": dataset.duplicate_count,
            "Active Version": f"v{dataset.active_version}",
        },
        numerical_stats=numerical_stats,
        findings=findings,
        question=analysis.question if analysis else None,
        sql_query=analysis.sql_query if analysis else None,
        result_preview=result_preview,
        insight_data=insight_data,
    )

    report = GeneratedReport(
        dataset_id=dataset.id,
        analysis_id=analysis.id if analysis else None,
        title=report_title,
        question=analysis.question if analysis else None,
        sql_query=analysis.sql_query if analysis else None,
        insights_json=insight_data or {"findings": findings},
        numerical_results_json=result_preview or {"numerical_stats": numerical_stats},
        file_path=str(file_path),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def _render_pdf(
    output_path: Path,
    title: str,
    dataset_name: str,
    overview: dict[str, Any],
    numerical_stats: list[dict[str, Any]],
    findings: list[str],
    question: str | None,
    sql_query: str | None,
    result_preview: dict[str, Any],
    insight_data: dict[str, Any],
) -> None:
    doc = SimpleDocTemplate(str(output_path), pagesize=letter, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    code_style = ParagraphStyle(
        "CodeBlock",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=8.5,
        leading=11,
        backColor=colors.HexColor("#f1f5f9"),
        borderPadding=6,
    )

    story: list[Any] = []
    story.append(Paragraph(title, styles["Title"]))
    story.append(
        Paragraph(
            f"Generated on: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Dataset: <b>{dataset_name}</b>",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 14))

    # 1. Dataset Overview
    story.append(Paragraph("1. Dataset Overview", styles["Heading2"]))
    overview_rows = [["Metric", "Value"]] + [[str(k), str(v)] for k, v in overview.items()]
    t_overview = Table(overview_rows, colWidths=[180, 220])
    t_overview.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t_overview)
    story.append(Spacer(1, 12))

    # 2. Summary Statistics
    if numerical_stats:
        story.append(Paragraph("2. Summary Statistics", styles["Heading2"]))
        stat_rows = [["Column", "Count", "Mean", "Median", "Min", "Max", "Std Dev"]]
        for s in numerical_stats[:12]:
            stat_rows.append(
                [
                    str(s.get("column", "")),
                    str(s.get("count", "")),
                    str(s.get("mean", "")),
                    str(s.get("median", "")),
                    str(s.get("min", "")),
                    str(s.get("max", "")),
                    str(s.get("std", "")),
                ]
            )
        t_stats = Table(stat_rows, repeatRows=1)
        t_stats.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(t_stats)
        story.append(Spacer(1, 12))

    # 3. Key Findings
    if findings:
        story.append(Paragraph("3. Key Dataset Findings", styles["Heading2"]))
        for f in findings:
            story.append(Paragraph(f"• {f}", styles["Normal"]))
            story.append(Spacer(1, 4))
        story.append(Spacer(1, 10))

    # 4. Analytical Query & Insights
    if question:
        story.append(Paragraph("4. Analytical Query & Business Insights", styles["Heading2"]))
        story.append(Paragraph(f"<b>Question:</b> {question}", styles["Normal"]))
        story.append(Spacer(1, 6))

        if sql_query:
            story.append(Paragraph("<b>Executed SQL Query:</b>", styles["Normal"]))
            story.append(Spacer(1, 4))
            story.append(Paragraph(sql_query.replace("<", "&lt;").replace(">", "&gt;"), code_style))
            story.append(Spacer(1, 8))

        if insight_data.get("direct_answer"):
            story.append(Paragraph(f"<b>Direct Answer:</b> {insight_data['direct_answer']}", styles["Normal"]))
            story.append(Spacer(1, 4))
        if insight_data.get("business_explanation"):
            story.append(
                Paragraph(f"<b>Business Insights:</b> {insight_data['business_explanation']}", styles["Normal"])
            )
            story.append(Spacer(1, 8))

        cols = result_preview.get("columns") or []
        rows = result_preview.get("rows") or []
        if cols and rows:
            story.append(Paragraph("<b>Numerical Results (Top Rows):</b>", styles["Normal"]))
            story.append(Spacer(1, 4))
            display_cols = cols[:6]
            table_data = [display_cols] + [
                [str(r.get(c, ""))[:30] for c in display_cols] for r in rows[:20]
            ]
            t_res = Table(table_data, repeatRows=1)
            t_res.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                        ("PADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(t_res)

    doc.build(story)


def list_reports(db: Session, dataset_id: int | None = None) -> list[GeneratedReport]:
    q = db.query(GeneratedReport)
    if dataset_id is not None:
        q = q.filter(GeneratedReport.dataset_id == dataset_id)
    return q.order_by(GeneratedReport.created_at.desc()).all()


def get_report_or_404(db: Session, report_id: int) -> GeneratedReport:
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail=f"Report {report_id} not found.")
    return report
