import io
import threading
from pathlib import Path
from uuid import UUID

import httpx
from django.conf import settings
from django.contrib.auth import authenticate
from django.http import FileResponse, HttpResponse
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from api.exceptions import (
    AppValidationError,
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
)
from api.models import AnalysisResult, Project, Repository, Report
from api.serializers import (
    AnalysisStartSerializer,
    AnalysisStatusSerializer,
    GitHubBranchItemSerializer,
    GitHubRepoItemSerializer,
    GitHubRepositoryCreateSerializer,
    LoginSerializer,
    ProjectCreateSerializer,
    ProjectSerializer,
    RegisterSerializer,
    ReportDetailSerializer,
    ReportSummarySerializer,
    RepositorySerializer,
    UserSerializer,
)
from services.project_service import AnalysisService, RepositoryService


# ─── Auth ─────────────────────────────────────────────────────────────────────

class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if not user:
            raise AuthenticationError("Invalid email or password")
        refresh = RefreshToken.for_user(user)
        return Response({"access_token": str(refresh.access_token)})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


# ─── Health ───────────────────────────────────────────────────────────────────

class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        db_status = "ok"
        storage_status = "ok"
        try:
            from django.db import connection
            connection.ensure_connection()
        except Exception:
            db_status = "degraded"
        try:
            settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            settings.REPO_DIR.mkdir(parents=True, exist_ok=True)
        except Exception:
            storage_status = "degraded"

        overall = "healthy" if db_status == "ok" and storage_status == "ok" else "degraded"
        return Response({
            "status": overall,
            "service": "AI Engineering Manager",
            "version": "2.0.0-django",
            "database": {"status": db_status},
            "storage": {
                "status": storage_status,
                "upload_dir": str(settings.UPLOAD_DIR),
                "repo_dir": str(settings.REPO_DIR),
            },
        })


# ─── Projects ─────────────────────────────────────────────────────────────────

class ProjectListCreateView(APIView):
    def get(self, request):
        projects = Project.objects.filter(owner=request.user).order_by("-created_at")
        return Response({
            "items": ProjectSerializer(projects, many=True).data,
            "total": projects.count(),
        })

    def post(self, request):
        serializer = ProjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = Project.objects.create(
            owner=request.user,
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description") or None,
        )
        return Response(ProjectSerializer(project).data, status=status.HTTP_201_CREATED)


class ProjectDetailView(APIView):
    def _get_project(self, request, pk):
        try:
            return Project.objects.get(id=pk, owner=request.user)
        except Project.DoesNotExist:
            raise NotFoundError("Project", pk)

    def get(self, request, pk):
        project = self._get_project(request, pk)
        return Response(ProjectSerializer(project).data)


# ─── Repositories ─────────────────────────────────────────────────────────────

class GitHubUserReposView(APIView):
    def get(self, request):
        username = request.query_params.get("username")
        token = request.query_params.get("token")
        repos = RepositoryService.fetch_user_repositories(username=username, token=token)
        return Response(GitHubRepoItemSerializer(repos, many=True).data)


class GitHubBranchesView(APIView):
    def get(self, request):
        github_url = request.query_params.get("github_url", "")
        token = request.query_params.get("token")
        branches = RepositoryService.fetch_repo_branches(github_url=github_url, token=token)
        return Response(GitHubBranchItemSerializer(branches, many=True).data)


class GitHubRepoAddView(APIView):
    def post(self, request):
        serializer = GitHubRepositoryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data
        repo = RepositoryService.add_github(
            owner=request.user,
            project_id=vd["project_id"],
            github_url=vd["github_url"],
            branch=vd.get("branch") or None,
        )
        return Response(RepositorySerializer(repo).data, status=status.HTTP_201_CREATED)


class UploadRepoView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        project_id = request.data.get("project_id")
        file = request.FILES.get("file")
        if not project_id or not file:
            raise AppValidationError("project_id and file are required")
        repo = RepositoryService.upload_zip(
            owner=request.user,
            project_id=project_id,
            file=file,
        )
        return Response(RepositorySerializer(repo).data, status=status.HTTP_201_CREATED)


# ─── Analysis ─────────────────────────────────────────────────────────────────

class StartAnalysisView(APIView):
    def post(self, request):
        serializer = AnalysisStartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        analysis = AnalysisService.start_analysis(
            owner=request.user,
            repository_id=serializer.validated_data["repository_id"],
        )
        return Response(AnalysisStatusSerializer(analysis).data, status=status.HTTP_202_ACCEPTED)


class AnalysisDetailView(APIView):
    def get(self, request, pk):
        try:
            analysis = AnalysisResult.objects.select_related(
                "repository__project"
            ).get(id=pk)
        except AnalysisResult.DoesNotExist:
            raise NotFoundError("Analysis", pk)
        if analysis.repository.project.owner_id != request.user.id:
            raise NotFoundError("Analysis", pk)
        return Response(AnalysisStatusSerializer(analysis).data)


# ─── Reports ──────────────────────────────────────────────────────────────────

class ReportListView(APIView):
    def get(self, request):
        reports = Report.objects.filter(project__owner=request.user).order_by("-created_at")
        return Response({
            "items": ReportSummarySerializer(reports, many=True).data,
            "total": reports.count(),
        })


class ReportDetailView(APIView):
    def _get_report(self, request, pk):
        try:
            report = Report.objects.get(id=pk, project__owner=request.user)
        except Report.DoesNotExist:
            raise NotFoundError("Report", pk)
        return report

    def get(self, request, pk):
        report = self._get_report(request, pk)
        return Response(ReportDetailSerializer(report).data)

    def delete(self, request, pk):
        report = self._get_report(request, pk)
        report.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReportPdfView(APIView):
    def get(self, request, pk):
        try:
            report = Report.objects.get(id=pk, project__owner=request.user)
        except Report.DoesNotExist:
            raise NotFoundError("Report", pk)
        if not report.pdf_path or not Path(report.pdf_path).exists():
            raise NotFoundError("PDF", pk)
        return FileResponse(
            open(report.pdf_path, "rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=f"engineering-report-{pk}.pdf",
        )


class ReportJsonView(APIView):
    def get(self, request, pk):
        try:
            report = Report.objects.get(id=pk, project__owner=request.user)
        except Report.DoesNotExist:
            raise NotFoundError("Report", pk)
        return Response(report.report_data)
