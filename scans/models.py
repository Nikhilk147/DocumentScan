from django.db import models

import uuid

from django.conf import settings
from django.db import models


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="documents")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    file = models.FileField(upload_to="documents/%Y/%m/")
    original_name = models.CharField(max_length=255, blank=True)
    mime_type = models.CharField(max_length=100, blank=True)
    sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    pages = models.PositiveIntegerField(default=1)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name or str(self.id)


class ScanJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PREPROCESSING = "preprocessing", "Preprocessing"
        EXTRACTING = "extracting", "Extracting"
        VALIDATING = "validating", "Validating"
        NEEDS_REVIEW = "needs_review", "Needs review"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    class Source(models.TextChoices):
        WEB = "web", "Web UI"
        API = "api", "API"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="jobs")
    schema = models.ForeignKey("schemas_app.Schema", on_delete=models.PROTECT, related_name="jobs")
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="scan_jobs"
    )
    schema_version = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.WEB)
    model_used = models.CharField(max_length=100, blank=True)
    retries = models.PositiveSmallIntegerField(default=0)
    error_message = models.TextField(blank=True)
    trace_id = models.CharField(max_length=100, blank=True, help_text="LangSmith trace id")
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Job {str(self.id)[:8]} [{self.status}]"


class ExtractionResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.OneToOneField(ScanJob, on_delete=models.CASCADE, related_name="result")
    raw_output = models.JSONField(default=dict, blank=True)
    final_output = models.JSONField(default=dict, blank=True)
    generated_query = models.TextField(blank=True)
    latency_ms = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"Result of {self.job_id}"


class FieldValue(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    result = models.ForeignKey(ExtractionResult, on_delete=models.CASCADE, related_name="values")
    field = models.ForeignKey("schemas_app.SchemaField", on_delete=models.PROTECT, related_name="values")
    value = models.TextField(blank=True)
    confidence = models.FloatField(null=True, blank=True)
    user_corrected = models.BooleanField(default=False)

    class Meta:
        unique_together = [("result", "field")]

    def __str__(self):
        return f"{self.field.key}={self.value[:30]}"


class ValidationIssue(models.Model):
    class Severity(models.TextChoices):
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(ScanJob, on_delete=models.CASCADE, related_name="issues")
    field_key = models.CharField(max_length=100, blank=True)
    rule = models.CharField(max_length=100)
    message = models.TextField(blank=True)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.ERROR)

    def __str__(self):
        return f"{self.rule}: {self.field_key}"

