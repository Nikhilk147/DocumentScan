from django.db.models import Prefetch

from core.permissions import AuthContext, visible_projects
from schemas_app.models import Schema


def sidebar(request):
    """Projects + schemas for the left sidebar (Postman-style collections tree)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    projects = (
        visible_projects(AuthContext(user=user))
        .prefetch_related(Prefetch("schemas", queryset=Schema.objects.filter(is_active=True), to_attr="active_schemas"))
        .distinct()
    )
    return {"sidebar_projects": projects}
