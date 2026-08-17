import asyncio
import logging
from pathlib import Path
from uuid import UUID, uuid4

import aiofiles
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.exceptions import AppValidationError, AuthorizationError, NotFoundError
from core.config import settings
from core.database import async_session_factory
from models.entities import AnalysisResult, AnalysisStatus, Project, Report, Repository, RepositorySource, User
from reports.pdf_generator import PDFReportGenerator
from services.orchestrator import AnalysisOrchestrator
from tools.repository_tool import RepositoryTool

logger = logging.getLogger(__name__)


class RepositoryService:
    @staticmethod
    async def add_github(
        db: AsyncSession, owner: User, project_id: UUID, github_url: str, branch: str | None = None
    ) -> Repository:
        project = await RepositoryService._verify_project(db, owner, project_id)
        repo_tool = RepositoryTool()
        local_path = await repo_tool.clone_github(github_url, branch)
        repo = Repository(
            project_id=project.id,
            source_type=RepositorySource.GITHUB,
            source_url=github_url,
            local_path=str(local_path),
            branch=branch,
        )
        db.add(repo)
        await db.commit()
        await db.refresh(repo)
        return repo

    @staticmethod
    async def upload_zip(db: AsyncSession, owner: User, project_id: UUID, file: UploadFile) -> Repository:
        project = await RepositoryService._verify_project(db, owner, project_id)
        filename = file.filename or ""
        if not filename.lower().endswith(".zip"):
            raise AppValidationError("Only ZIP files are supported")

        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        upload_path = upload_dir / f"{uuid4()}_{filename}"

        async with aiofiles.open(upload_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                await f.write(chunk)

        repo_tool = RepositoryTool()
        destination_name = Path(filename).stem
        extracted = await repo_tool.extract_zip(upload_path, destination_name)
        upload_path.unlink(missing_ok=True)

        repo = Repository(
            project_id=project.id,
            source_type=RepositorySource.UPLOAD,
            source_url=filename,
            local_path=str(extracted),
        )
        db.add(repo)
        await db.commit()
        await db.refresh(repo)
        return repo

    @staticmethod
    async def fetch_user_repositories(username: str | None = None, token: str | None = None) -> list[dict]:
        import httpx

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "AIEngineeringManager/1.0",
        }
        if token and token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"
            url = "https://api.github.com/user/repos?sort=updated&per_page=100"
        elif username and username.strip():
            url = f"https://api.github.com/users/{username.strip()}/repos?sort=updated&per_page=100"
        else:
            raise AppValidationError("Please provide a GitHub username or personal access token")

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers, timeout=15.0)
            if resp.status_code == 401:
                raise AppValidationError("Invalid GitHub access token")
            if resp.status_code == 404:
                raise AppValidationError("GitHub user not found")
            if resp.status_code != 200:
                raise AppValidationError(f"Failed to fetch repositories from GitHub ({resp.status_code})")

            data = resp.json()
            if not isinstance(data, list):
                return []

            repos = []
            for item in data:
                repos.append({
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "full_name": item.get("full_name"),
                    "html_url": item.get("html_url"),
                    "description": item.get("description"),
                    "stargazers_count": item.get("stargazers_count", 0),
                    "language": item.get("language"),
                    "default_branch": item.get("default_branch", "main"),
                    "private": item.get("private", False),
                    "updated_at": item.get("updated_at"),
                })
            return repos

    @staticmethod
    async def fetch_repo_branches(github_url: str, token: str | None = None) -> list[dict]:
        import httpx
        from utils.patterns import normalize_github_url

        repo_slug, _ = normalize_github_url(github_url)
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "AIEngineeringManager/1.0",
        }
        if token and token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"

        url = f"https://api.github.com/repos/{repo_slug}/branches?per_page=100"
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers, timeout=15.0)
            if resp.status_code != 200:
                return []
            data = resp.json()
            if not isinstance(data, list):
                return []
            return [{"name": item.get("name"), "is_default": False} for item in data]

    @staticmethod
    async def _verify_project(db: AsyncSession, owner: User, project_id: UUID) -> Project:
        result = await db.execute(
            select(Project).where(Project.id == project_id, Project.owner_id == owner.id)
        )
        project = result.scalar_one_or_none()
        if not project:
            raise AuthorizationError("Project not found or access denied")
        return project


class AnalysisService:
    @staticmethod
    async def start_analysis(db: AsyncSession, owner: User, repository_id: UUID) -> AnalysisResult:
        result = await db.execute(
            select(Repository)
            .join(Project, Repository.project_id == Project.id)
            .where(Repository.id == repository_id, Project.owner_id == owner.id)
        )
        repository = result.scalar_one_or_none()
        if not repository:
            raise AuthorizationError("Repository not found or access denied")

        analysis = AnalysisResult(
            repository_id=repository.id,
            status=AnalysisStatus.CLONING,
            progress=2,
            current_step="Preparing repository for analysis",
        )
        db.add(analysis)
        await db.commit()
        await db.refresh(analysis)

        # Launch background analysis asynchronously
        asyncio.create_task(
            AnalysisService._run_background(
                analysis.id, Path(repository.local_path), repository.project_id
            )
        )
        return analysis

    @staticmethod
    async def _run_background(analysis_id: UUID, repo_path: Path, project_id: UUID) -> None:
        orchestrator = AnalysisOrchestrator()
        try:
            result = await orchestrator.run_analysis(analysis_id, repo_path)
            report_data = result["report"]
            pdf_gen = PDFReportGenerator()
            pdf_path = pdf_gen.generate(report_data, analysis_id)

            async with async_session_factory() as db:
                report = Report(
                    project_id=project_id,
                    analysis_result_id=analysis_id,
                    title=f"Engineering Report - {analysis_id}",
                    overall_score=report_data.get("overall_score", 0),
                    summary=report_data.get("executive_summary", ""),
                    report_data={
                        **report_data,
                        "static_analysis_summary": {
                            "languages": result["static_analysis"].get("filesystem", {}).get("languages", {}),
                            "total_files": result["static_analysis"].get("filesystem", {}).get("total_files", 0),
                            "security_findings": result["static_analysis"].get("security_scan", {}).get("finding_count", 0),
                        },
                        "agent_outputs": result["agent_outputs"],
                    },
                    pdf_path=str(pdf_path) if pdf_path else None,
                )
                db.add(report)
                await db.commit()
        except Exception as exc:
            logger.exception(f"Background analysis failed for {analysis_id}: {exc}")
