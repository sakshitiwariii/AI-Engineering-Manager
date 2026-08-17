from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from api.models import AnalysisResult, Project, Repository, Report, User


# ─── Auth ─────────────────────────────────────────────────────────────────────

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["email", "full_name", "password"]

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "is_active", "created_at"]


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()


# ─── Projects ─────────────────────────────────────────────────────────────────

class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["id", "name", "description", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class ProjectCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")


# ─── Repositories ─────────────────────────────────────────────────────────────

class RepositorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Repository
        fields = ["id", "project_id", "source_type", "source_url", "local_path", "branch", "created_at"]
        read_only_fields = ["id", "created_at"]


class GitHubRepositoryCreateSerializer(serializers.Serializer):
    project_id = serializers.UUIDField()
    github_url = serializers.CharField(max_length=1024)
    branch = serializers.CharField(required=False, allow_blank=True, default=None)

    def validate_github_url(self, value):
        value = value.strip()
        if not value.startswith("http://") and not value.startswith("https://"):
            value = f"https://github.com/{value.lstrip('/')}"
        return value


class GitHubRepoItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    full_name = serializers.CharField()
    html_url = serializers.CharField()
    description = serializers.CharField(allow_null=True, required=False)
    stargazers_count = serializers.IntegerField(default=0)
    language = serializers.CharField(allow_null=True, required=False)
    default_branch = serializers.CharField(default="main")
    private = serializers.BooleanField(default=False)
    updated_at = serializers.CharField(allow_null=True, required=False)


class GitHubBranchItemSerializer(serializers.Serializer):
    name = serializers.CharField()
    is_default = serializers.BooleanField(default=False)


# ─── Analysis ─────────────────────────────────────────────────────────────────

class AnalysisStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalysisResult
        fields = [
            "id", "repository_id", "status", "progress",
            "current_step", "error_message",
            "started_at", "completed_at", "created_at",
        ]
        read_only_fields = fields


class AnalysisStartSerializer(serializers.Serializer):
    repository_id = serializers.UUIDField()


# ─── Reports ──────────────────────────────────────────────────────────────────

class ReportSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = ["id", "project_id", "analysis_result_id", "title", "overall_score", "summary", "created_at"]
        read_only_fields = fields


class ReportDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = [
            "id", "project_id", "analysis_result_id", "title",
            "overall_score", "summary", "report_data", "created_at",
        ]
        read_only_fields = fields
