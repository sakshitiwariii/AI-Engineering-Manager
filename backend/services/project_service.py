import asyncio
import logging
import threading
from pathlib import Path
from uuid import UUID, uuid4

from django.conf import settings

from api.exceptions import AuthorizationError, NotFoundError, AppValidationError
from api.models import AnalysisResult, AnalysisStatusChoices, Project, Repository, RepositorySource, Report
from reports.pdf_generator import PDFReportGenerator
from services.orchestrator import AnalysisOrchestrator
from tools.repository_tool import RepositoryTool

logger = logging.getLogger(__name__)


class RepositoryService:
    @staticmethod
    def add_github(owner, project_id: UUID, github_url: str, branch: str | None = None) -> Repository:
        project = RepositoryService._verify_project(owner, project_id)
        repo_tool = RepositoryTool()
        local_path = asyncio.run(repo_tool.clone_github(github_url, branch))
        repo = Repository.objects.create(
            project=project,
            source_type=RepositorySource.GITHUB,
            source_url=github_url,
            local_path=str(local_path),
            branch=branch,
        )
        return repo

    @staticmethod
    def upload_zip(owner, project_id: UUID, file) -> Repository:
        project = RepositoryService._verify_project(owner, project_id)
        if not file.name or not file.name.lower().endswith(".zip"):
            raise AppValidationError("Only ZIP files are supported")

        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        upload_path = upload_dir / f"{uuid4()}_{file.name}"

        with open(upload_path, "wb") as f:
            for chunk in file.chunks():
                f.write(chunk)

        repo_tool = RepositoryTool()
        destination_name = Path(file.name).stem
        extracted = asyncio.run(repo_tool.extract_zip(upload_path, destination_name))
        upload_path.unlink(missing_ok=True)

        repo = Repository.objects.create(
            project=project,
            source_type=RepositorySource.UPLOAD,
            source_url=file.name,
            local_path=str(extracted),
        )
        return repo

    @staticmethod
    def fetch_user_repositories(username: str | None = None, token: str | None = None) -> list[dict]:
        import httpx

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "AIEngineeringManager/1.0",
        }
        if token:
            headers["Authorization"] = f"Bearer {token.strip()}"
            url = "https://api.github.com/user/repos?sort=updated&per_page=100"
        elif username and username.strip():
            url = f"https://api.github.com/users/{username.strip()}/repos?sort=updated&per_page=100"
        else:
            raise AppValidationError("Please provide a GitHub username or personal access token")

        resp = httpx.get(url, headers=headers, timeout=15.0)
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
    def fetch_repo_branches(github_url: str, token: str | None = None) -> list[dict]:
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
        resp = httpx.get(url, headers=headers, timeout=15.0)
        if resp.status_code != 200:
            return []
        data = resp.json()
        if not isinstance(data, list):
            return []
        return [{"name": item.get("name"), "is_default": False} for item in data]

    @staticmethod
    def _verify_project(owner, project_id: UUID) -> Project:
        try:
            return Project.objects.get(id=project_id, owner=owner)
        except Project.DoesNotExist:
            raise AuthorizationError("Project not found or access denied")


class AnalysisService:
    @staticmethod
    def start_analysis(owner, repository_id: UUID) -> AnalysisResult:
        try:
            repository = Repository.objects.select_related("project").get(id=repository_id)
        except Repository.DoesNotExist:
            raise AuthorizationError("Repository not found or access denied")

        if repository.project.owner_id != owner.id:
            raise AuthorizationError("Repository not found or access denied")

        analysis = AnalysisResult.objects.create(
            repository=repository,
            status=AnalysisStatusChoices.CLONING,
            progress=2,
            current_step="Preparing repository for analysis",
        )

        # Run background analysis in a daemon thread
        thread = threading.Thread(
            target=AnalysisService._run_background,
            args=(analysis.id, Path(repository.local_path), repository.project_id),
            daemon=True,
        )
        thread.start()
        return analysis

    @staticmethod
    def _run_background(analysis_id: UUID, repo_path: Path, project_id: UUID) -> None:
        import django
        django.db.connections.close_all()

        # Mark as cloning so the frontend shows progress immediately
        try:
            analysis = AnalysisResult.objects.get(id=analysis_id)
            analysis.status = AnalysisStatusChoices.CLONING
            analysis.progress = 5
            analysis.current_step = "Repository ready, starting analysis"
            analysis.save()
        except Exception as e:
            logger.warning(f"Could not set cloning status: {e}")

        orchestrator = AnalysisOrchestrator()
        try:
            result = orchestrator.run_analysis(analysis_id, repo_path)
            report_data = result["report"]
            pdf_gen = PDFReportGenerator()
            pdf_path = pdf_gen.generate(report_data, analysis_id)

            Report.objects.create(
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
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception(f"Background analysis failed for {analysis_id}: {exc}")
