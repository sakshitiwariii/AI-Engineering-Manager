from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user
from api.exceptions import AuthorizationError, NotFoundError
from core.database import get_db
from models.entities import AnalysisResult, Project, Repository, User
from models.schemas import AnalysisStart, AnalysisStatusResponse
from services.project_service import AnalysisService

router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.post("/start", response_model=AnalysisStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_analysis(
    analysis_in: AnalysisStart,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AnalysisService.start_analysis(
        db=db,
        owner=current_user,
        repository_id=analysis_in.repository_id,
    )


@router.get("/{analysis_id}", response_model=AnalysisStatusResponse)
async def get_analysis_status(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AnalysisResult)
        .join(Repository, AnalysisResult.repository_id == Repository.id)
        .join(Project, Repository.project_id == Project.id)
        .where(AnalysisResult.id == analysis_id, Project.owner_id == current_user.id)
    )
    analysis = result.scalar_one_or_none()
    if not analysis:
        raise NotFoundError("Analysis", analysis_id)
    return analysis
