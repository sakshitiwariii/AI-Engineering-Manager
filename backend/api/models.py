import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email, full_name, password=None):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, full_name=full_name)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, password=None):
        user = self.create_user(email, full_name, password)
        user.is_staff = True
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    class Meta:
        db_table = "users"

    def __str__(self):
        return self.email


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="projects")
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "projects"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class RepositorySource(models.TextChoices):
    GITHUB = "github", "GitHub"
    UPLOAD = "upload", "Upload"


class Repository(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="repositories")
    source_type = models.CharField(max_length=20, choices=RepositorySource.choices)
    source_url = models.CharField(max_length=1024, blank=True, null=True)
    local_path = models.CharField(max_length=1024)
    branch = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "repositories"

    def __str__(self):
        return f"{self.source_type}: {self.source_url or self.local_path}"


class AnalysisStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    CLONING = "cloning", "Cloning"
    SCANNING = "scanning", "Scanning"
    STATIC_ANALYSIS = "static_analysis", "Static Analysis"
    RUNNING_AGENTS = "running_agents", "Running Agents"
    AGGREGATING = "aggregating", "Aggregating"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class AnalysisResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name="analysis_results")
    status = models.CharField(
        max_length=30,
        choices=AnalysisStatusChoices.choices,
        default=AnalysisStatusChoices.PENDING,
        db_index=True,
    )
    progress = models.IntegerField(default=0)
    current_step = models.CharField(max_length=255, blank=True, null=True)
    static_analysis = models.JSONField(blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "analysis_results"

    def __str__(self):
        return f"Analysis {self.id} ({self.status})"


class AgentOutput(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    analysis_result = models.ForeignKey(
        AnalysisResult, on_delete=models.CASCADE, related_name="agent_outputs"
    )
    agent_name = models.CharField(max_length=100)
    output_data = models.JSONField()
    execution_time_ms = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "agent_outputs"
        unique_together = [("analysis_result", "agent_name")]

    def __str__(self):
        return f"{self.agent_name} → {self.analysis_result_id}"


class Report(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="reports")
    analysis_result = models.OneToOneField(
        AnalysisResult, on_delete=models.CASCADE, related_name="report"
    )
    title = models.CharField(max_length=255)
    overall_score = models.FloatField(default=0.0)
    summary = models.TextField()
    report_data = models.JSONField()
    pdf_path = models.CharField(max_length=1024, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reports"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
