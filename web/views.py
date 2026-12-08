from django.shortcuts import render

import hashlib
import json
import mimetypes
import re

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import AccountType
from accounts.service import ServiceError, register_personal
from core.permissions import AuthContext, can, visible_projects
from organization.services import audit
from projects.models import Project
from scans.models import Document, ScanJob
from scans.services import run_stub_extraction
from schemas_app.models import Schema, SchemaField

ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
MAX_UPLOAD = 10 * 1024 * 1024
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,99}$")


def _ctx(request):
    return AuthContext(user=request.user)


def _project(request, project_id, action="project.view"):
    project = get_object_or_404(Project.objects.select_related("owner_org"), pk=project_id)
    if not can(_ctx(request), "project.view", project):
        raise Http404
    if not can(_ctx(request), action, project):
        raise PermissionDenied
    return project


# ------------------------------------------------------------------ public pages
def landing(request):
    if request.user.is_authenticated:
        return redirect("web:dashboard")
    return render(request, "web/landing.html")


def signup(request):
    if request.user.is_authenticated:
        return redirect("web:dashboard")
    error, form = None, {}
    if request.method == "POST":
        form = request.POST
        try:
            user = register_personal(form.get("email", ""), form.get("password", ""), form.get("name", "").strip())
        except ServiceError as exc:
            error = exc.message
        else:
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "Welcome to DocuScan! Create your first project to get started.")
            return redirect("web:dashboard")
    return render(request, "web/signup.html", {"error": error, "form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("web:dashboard")
    error, email = None, ""
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        user = authenticate(request, username=email, password=request.POST.get("password", ""))
        if user is None:
            error = "Invalid email or password."
        elif user.organization_id and not user.organization.is_active:
            error = "This organization is suspended."
        else:
            login(request, user)
            nxt = request.GET.get("next", "")
            return redirect(nxt if nxt.startswith("/app/") else "web:dashboard")
    return render(request, "web/login.html", {"error": error, "email": email})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("web:landing")


# ------------------------------------------------------------------ app pages
@login_required
def dashboard(request):
    projects = (
        visible_projects(_ctx(request))
        .annotate(schema_count=Count("schemas", distinct=True), scan_count=Count("documents__jobs", distinct=True))
        .distinct()
    )
    return render(request, "web/dashboard.html", {"projects": projects, "can_create": _can_create_project(request.user)})


def _can_create_project(user):
    if user.account_type == AccountType.PERSONAL:
        return True
    return user.org_role in ("owner", "admin") and user.organization.is_active


@login_required
@require_POST
def project_create(request):
    user = request.user
    name = request.POST.get("name", "").strip()
    if not _can_create_project(user):
        raise PermissionDenied
    if not name:
        messages.error(request, "Project name is required.")
        return redirect("web:dashboard")
    kwargs = {"owner_user": user} if user.account_type == AccountType.PERSONAL else {"owner_org": user.organization}
    project = Project.objects.create(name=name, description=request.POST.get("description", "").strip(), **kwargs)
    audit(user, "project.created", target=project, metadata={"name": name})
    messages.success(request, f"Project “{name}” created.")
    return redirect("web:project_detail", project_id=project.id)


@login_required
def project_detail(request, project_id):
    project = _project(request, project_id)
    c = _ctx(request)
    schemas = project.schemas.filter(is_active=True).prefetch_related("fields")
    jobs = ScanJob.objects.filter(document__project=project).select_related("schema", "document", "triggered_by")[:20]
    return render(request, "web/project.html", {
        "project": project,
        "schemas": schemas,
        "jobs": jobs,
        "can_edit": can(c, "schema.edit", project),
        "can_scan": can(c, "scan.run", project),
        "selected_schema": request.GET.get("schema", ""),
        "tab": request.GET.get("tab", "scan"),
    })


@login_required
@require_http_methods(["GET", "POST"])
def schema_create(request, project_id):
    project = _project(request, project_id, "schema.edit")
    error = None
    rows = [{"key": "", "label": "", "data_type": "string", "required": False, "enum": ""}]
    if request.method == "POST":
        p = request.POST
        name = p.get("name", "").strip()
        keys, labels, types = p.getlist("f_key"), p.getlist("f_label"), p.getlist("f_type")
        required, enums = p.getlist("f_required"), p.getlist("f_enum")
        rows = [
            {
                "key": k.strip(),
                "label": labels[i].strip() if i < len(labels) else "",
                "data_type": types[i] if i < len(types) else "string",
                "required": (required[i] == "1") if i < len(required) else False,
                "enum": enums[i].strip() if i < len(enums) else "",
            }
            for i, k in enumerate(keys) if k.strip()
        ]
        error = _validate_schema_form(project, name, p.get("output_format", "json"), rows)
        rows = rows or [{"key": "", "label": "", "data_type": "string", "required": False, "enum": ""}]
        if not error:
            schema = Schema.objects.create(
                project=project, name=name, output_format=p.get("output_format", "json"),
                target_table=p.get("target_table", "").strip(), doc_description=p.get("doc_description", "").strip(),
            )
            for i, r in enumerate(rows):
                SchemaField.objects.create(
                    schema=schema, key=r["key"], label=r["label"], data_type=r["data_type"], required=r["required"],
                    enum_values=[v.strip() for v in r["enum"].split(",") if v.strip()], position=i,
                )
            audit(request.user, "schema.created", org=project.owner_org, target=schema, metadata={"name": name})
            messages.success(request, f"Schema “{name}” created. You can scan with it now.")
            return redirect(f"{project_url(project)}?schema={schema.id}")
    return render(request, "web/schema_form.html", {
        "project": project, "error": error, "post": request.POST, "initial_rows": rows,
    })

def project_url(project):
    from django.urls import reverse
    return reverse("web:project_detail", args=[project.id])


def _validate_schema_form(project, name, output_format, rows):
    if not name:
        return "Give the schema a name."
    if project.schemas.filter(name=name).exists():
        return "A schema with this name already exists in this project."
    if output_format not in Schema.OutputFormat.values:
        return "Choose JSON or SQL output."
    if not rows:
        return "Add at least one field."
    keys = [r["key"] for r in rows]
    if len(keys) != len(set(keys)):
        return "Field keys must be unique."
    for r in rows:
        if not KEY_RE.match(r["key"]):
            return f"Field key “{r['key']}” must be lowercase letters, digits or underscores, starting with a letter."
        if r["data_type"] not in SchemaField.DataType.values:
            return f"Unknown type for “{r['key']}”."
        if r["data_type"] == "enum" and not r["enum"]:
            return f"Enter the allowed values for “{r['key']}” (comma separated)."
    return None


@login_required
@require_POST
def scan_create(request, project_id):
    project = _project(request, project_id, "scan.run")
    schema = project.schemas.filter(pk=request.POST.get("schema") or None, is_active=True).first()
    upload = request.FILES.get("file")
    back = f"{project_url(project)}?tab=scan"
    if schema is None:
        messages.error(request, "Choose a schema first.")
        return redirect(back)
    if upload is None:
        messages.error(request, "Choose a document to upload.")
        return redirect(f"{back}&schema={schema.id}")
    ext = "." + upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
    if ext not in ALLOWED_EXT:
        messages.error(request, "Unsupported file type. Upload PNG, JPG, WEBP or PDF.")
        return redirect(f"{back}&schema={schema.id}")
    if upload.size > MAX_UPLOAD:
        messages.error(request, "File is too large (max 10 MB).")
        return redirect(f"{back}&schema={schema.id}")

    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    upload.seek(0)
    doc = Document.objects.create(
        project=project, uploaded_by=request.user, file=upload, original_name=upload.name[:255],
        mime_type=mimetypes.guess_type(upload.name)[0] or "application/octet-stream", sha256=digest.hexdigest(),
    )
    job = ScanJob.objects.create(
        document=doc, schema=schema, triggered_by=request.user, schema_version=schema.version,
        source=ScanJob.Source.WEB,
    )
    run_stub_extraction(job)  # later: enqueue the real pipeline instead
    audit(request.user, "scan.run", org=project.owner_org, target=job, metadata={"schema": schema.name})
    return redirect("web:scan_detail", job_id=job.id)


@login_required
def scan_detail(request, job_id):
    job = get_object_or_404(
        ScanJob.objects.select_related("document__project__owner_org", "schema", "triggered_by"), pk=job_id
    )
    project = _project(request, job.document.project_id, "scan.view")
    result = getattr(job, "result", None)
    fields = []
    if result:
        for fv in result.values.select_related("field").order_by("field__position"):
            fields.append({"label": fv.field.label or fv.field.key, "key": fv.field.key,
                           "type": fv.field.data_type, "required": fv.field.required, "value": fv.value})
    return render(request, "web/scan_detail.html", {
        "job": job, "project": project, "result": result, "fields": fields,
        "json_text": json.dumps(result.final_output, indent=2, ensure_ascii=False) if result else "",
        "is_image": job.document.mime_type.startswith("image/"),
    })


@login_required
def document_file(request, doc_id):
    """Permission-checked file serving (documents are never exposed via a public media URL)."""
    doc = get_object_or_404(Document.objects.select_related("project__owner_org"), pk=doc_id)
    if not can(_ctx(request), "scan.view", doc.project):
        raise Http404
    return FileResponse(doc.file.open("rb"), content_type=doc.mime_type or "application/octet-stream")

