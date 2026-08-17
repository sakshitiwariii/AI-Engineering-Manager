from django.urls import path

from api.views import (
    AnalysisDetailView,
    GitHubBranchesView,
    GitHubRepoAddView,
    GitHubUserReposView,
    HealthView,
    LoginView,
    MeView,
    ProjectDetailView,
    ProjectListCreateView,
    RegisterView,
    ReportDetailView,
    ReportJsonView,
    ReportListView,
    ReportPdfView,
    StartAnalysisView,
    UploadRepoView,
)

urlpatterns = [
    # Health
    path("health", HealthView.as_view(), name="health"),

    # Auth
    path("auth/register", RegisterView.as_view(), name="auth-register"),
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("auth/me", MeView.as_view(), name="auth-me"),
    path("me", MeView.as_view(), name="me"),

    # Projects
    path("projects", ProjectListCreateView.as_view(), name="project-list"),
    path("projects/<uuid:pk>", ProjectDetailView.as_view(), name="project-detail"),

    # Repositories
    path("repositories/github/user-repos", GitHubUserReposView.as_view(), name="github-user-repos"),
    path("repositories/github/branches", GitHubBranchesView.as_view(), name="github-branches"),
    path("repositories/github", GitHubRepoAddView.as_view(), name="github-add"),
    path("repositories/upload", UploadRepoView.as_view(), name="repo-upload"),

    # Analysis
    path("analysis/start", StartAnalysisView.as_view(), name="analysis-start"),
    path("analysis/<uuid:pk>", AnalysisDetailView.as_view(), name="analysis-detail"),

    # Reports
    path("reports", ReportListView.as_view(), name="report-list"),
    path("reports/<uuid:pk>", ReportDetailView.as_view(), name="report-detail"),
    path("reports/<uuid:pk>/pdf", ReportPdfView.as_view(), name="report-pdf"),
    path("reports/<uuid:pk>/json", ReportJsonView.as_view(), name="report-json"),
]
