from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ----------------- Auth Schemas -----------------
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


# ----------------- Project Schemas -----------------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    items: List[ProjectResponse]
    total: int


# ----------------- Repository Schemas -----------------
class GitHubRepoAdd(BaseModel):
    project_id: UUID
    github_url: str
    branch: Optional[str] = None


class GitHubRepoItem(BaseModel):
    id: int
    name: str
    full_name: str
    html_url: str
    description: Optional[str] = None
    stargazers_count: int = 0
    language: Optional[str] = None
    default_branch: str = "main"
    private: bool = False
    updated_at: Optional[str] = None


class GitHubBranchItem(BaseModel):
    name: str
    is_default: bool = False


class RepositoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    source_type: str
    source_url: Optional[str] = None
    local_path: str
    branch: Optional[str] = None
    created_at: datetime


# ----------------- Analysis Schemas -----------------
class AnalysisStart(BaseModel):
    repository_id: UUID


class AnalysisStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    repository_id: UUID
    status: str
    progress: int
    current_step: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


# ----------------- Report Schemas -----------------
class ReportSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    analysis_result_id: UUID
    title: str
    overall_score: float
    summary: str
    created_at: datetime


class ReportDetailResponse(ReportSummaryResponse):
    report_data: Dict[str, Any]
    pdf_path: Optional[str] = None


class ReportListResponse(BaseModel):
    items: List[ReportSummaryResponse]
    total: int


# ----------------- Health Schema -----------------
class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    service: str = "ai-engineering-manager-fastapi"
