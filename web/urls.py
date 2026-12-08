from django.urls import path

from . import views

app_name = "web"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("app/", views.dashboard, name="dashboard"),
    path("app/projects/new/", views.project_create, name="project_create"),
    path("app/projects/<uuid:project_id>/", views.project_detail, name="project_detail"),
    path("app/projects/<uuid:project_id>/schemas/new/", views.schema_create, name="schema_create"),
    path("app/projects/<uuid:project_id>/scan/", views.scan_create, name="scan_create"),
    path("app/scans/<uuid:job_id>/", views.scan_detail, name="scan_detail"),
    path("app/documents/<uuid:doc_id>/file/", views.document_file, name="document_file"),
]