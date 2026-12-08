from django.contrib import admin

from django.contrib import admin, messages

from .models import Document, ExtractionResult, FieldValue, ScanJob, ValidationIssue


class FieldValueInline(admin.TabularInline):
    model = FieldValue
    extra = 0


class ValidationIssueInline(admin.TabularInline):
    model = ValidationIssue
    extra = 0


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "project", "uploaded_by", "mime_type", "pages", "uploaded_at")
    list_filter = ("project",)
    search_fields = ("original_name", "sha256")
    readonly_fields = ("sha256",)


@admin.register(ScanJob)
class ScanJobAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "schema", "triggered_by", "source", "retries", "created_at", "finished_at")
    list_filter = ("status", "source", "schema__project")
    search_fields = ("id", "triggered_by__email", "error_message")
    date_hierarchy = "created_at"
    inlines = [ValidationIssueInline]
    actions = ["requeue_jobs"]

    @admin.action(description="Re-queue selected jobs")
    def requeue_jobs(self, request, queryset):
        n = queryset.filter(status__in=["failed", "needs_review"]).update(status=ScanJob.Status.QUEUED, error_message="")
        self.message_user(request, f"{n} job(s) re-queued (worker wiring comes in Step 3).", messages.INFO)


@admin.register(ExtractionResult)
class ExtractionResultAdmin(admin.ModelAdmin):
    list_display = ("job", "latency_ms")
    inlines = [FieldValueInline]

