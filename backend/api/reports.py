import os
from pathlib import Path
from uuid import UUID
from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user
from api.exceptions import NotFoundError
from core.database import get_db
from models.entities import Project, Report, User
from models.schemas import ReportDetailResponse, ReportListResponse, ReportSummaryResponse
from reports.pdf_generator import PDFReportGenerator

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=ReportListResponse)
async def list_reports(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Report)
        .join(Project, Report.project_id == Project.id)
        .where(Project.owner_id == current_user.id)
        .order_by(Report.created_at.desc())
    )
    count_query = (
        select(func.count())
        .select_from(Report)
        .join(Project, Report.project_id == Project.id)
        .where(Project.owner_id == current_user.id)
    )

    total = await db.scalar(count_query) or 0
    result = await db.execute(query)
    reports = result.scalars().all()

    return ReportListResponse(items=list(reports), total=total)


@router.get("/{report_id}", response_model=ReportDetailResponse)
async def get_report_detail(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Report)
        .join(Project, Report.project_id == Project.id)
        .where(Report.id == report_id, Project.owner_id == current_user.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("Report", report_id)
    return report


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Report)
        .join(Project, Report.project_id == Project.id)
        .where(Report.id == report_id, Project.owner_id == current_user.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("Report", report_id)

    if report.pdf_path and os.path.exists(report.pdf_path):
        try:
            os.remove(report.pdf_path)
        except OSError:
            pass

    await db.delete(report)
    await db.commit()


@router.get("/{report_id}/pdf")
async def download_report_pdf(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Report)
        .join(Project, Report.project_id == Project.id)
        .where(Report.id == report_id, Project.owner_id == current_user.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("Report", report_id)

    pdf_path = Path(report.pdf_path) if report.pdf_path else None
    if not pdf_path or not pdf_path.exists():
        pdf_gen = PDFReportGenerator()
        pdf_path = pdf_gen.generate(report.report_data, report.analysis_result_id)
        if pdf_path:
            report.pdf_path = str(pdf_path)
            await db.commit()

    if not pdf_path or not pdf_path.exists():
        raise NotFoundError("Report PDF", report_id)

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"engineering-report-{report.id}.pdf",
    )


@router.get("/{report_id}/json")
async def download_report_json(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Report)
        .join(Project, Report.project_id == Project.id)
        .where(Report.id == report_id, Project.owner_id == current_user.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundError("Report", report_id)

    payload = {
        "id": str(report.id),
        "title": report.title,
        "overall_score": report.overall_score,
        "summary": report.summary,
        "created_at": report.created_at.isoformat() if report.created_at else None,
        "report_data": report.report_data,
    }
    return JSONResponse(content=payload)
