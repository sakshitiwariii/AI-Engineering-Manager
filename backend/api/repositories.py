from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user
from core.database import get_db
from models.entities import User
from models.schemas import GitHubBranchItem, GitHubRepoAdd, GitHubRepoItem, RepositoryResponse
from services.project_service import RepositoryService

router = APIRouter(prefix="/repositories", tags=["Repositories"])


@router.get("/github/user-repos", response_model=List[GitHubRepoItem])
async def get_user_github_repos(
    username: Optional[str] = Query(None),
    token: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
):
    return await RepositoryService.fetch_user_repositories(username=username, token=token)


@router.get("/github/branches", response_model=List[GitHubBranchItem])
async def get_github_branches(
    github_url: str = Query(...),
    token: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
):
    return await RepositoryService.fetch_repo_branches(github_url=github_url, token=token)


@router.post("/github", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
async def add_github_repo(
    repo_in: GitHubRepoAdd,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await RepositoryService.add_github(
        db=db,
        owner=current_user,
        project_id=repo_in.project_id,
        github_url=repo_in.github_url,
        branch=repo_in.branch,
    )


@router.post("/upload", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
async def upload_repo(
    project_id: UUID = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await RepositoryService.upload_zip(
        db=db,
        owner=current_user,
        project_id=project_id,
        file=file,
    )
