"""
Single source of truth for authorization: can(ctx, action, project).

Levels: read(1) < write(2) < manage(3).
- Personal account: manage on its own personal projects only.
- Org owner/admin: manage on every project of THEIR organization.
- Org member: only the level granted via ProjectMember.
- Org viewer: read at most, even if granted more.
- API key: scoped to ONE project and only integration actions (view / run / read scans).
"""
from dataclasses import dataclass
from typing import Optional

from accounts.models import AccountType, ApiKey, OrgRole, User
from projects.models import Project, ProjectMember

LEVELS = {"read": 1, "write": 2, "manage": 3}
LEVEL_NAMES = {v: k for k, v in LEVELS.items()}

ACTION_LEVEL = {
    "project.view": "read",
    "schema.view": "read",
    "scan.view": "read",
    "schema.edit": "write",
    "scan.run": "write",
    "scan.correct": "write",
    "project.edit": "manage",
    "project.delete": "manage",
    "project.members": "manage",
    "apikey.manage": "manage",
}
API_KEY_ACTIONS = {"project.view", "schema.view", "scan.run", "scan.view"}


@dataclass
class AuthContext:
    user: User
    api_key: Optional[ApiKey] = None


def access_level(ctx: AuthContext, project: Project) -> int:
    user = ctx.user
    if not user.is_active:
        return 0
    if ctx.api_key is not None and ctx.api_key.project_id != project.id:
        return 0

    if project.owner_user_id:  # personal project
        owns = project.owner_user_id == user.id and user.account_type == AccountType.PERSONAL
        return LEVELS["manage"] if owns else 0

    org = project.owner_org
    if not org.is_active or user.account_type == AccountType.PERSONAL or user.organization_id != org.id:
        return 0
    if user.org_role in (OrgRole.OWNER, OrgRole.ADMIN):
        return LEVELS["manage"]
    pm = ProjectMember.objects.filter(project=project, user=user).first()
    level = LEVELS[pm.access] if pm else 0
    if user.org_role == OrgRole.VIEWER:
        level = min(level, LEVELS["read"])
    return level


def can(ctx: AuthContext, action: str, project: Project) -> bool:
    if ctx.api_key is not None and action not in API_KEY_ACTIONS:
        return False
    return access_level(ctx, project) >= LEVELS[ACTION_LEVEL[action]]


def is_org_admin(ctx: AuthContext) -> bool:
    u = ctx.user
    return (
        ctx.api_key is None
        and u.is_active
        and u.account_type != AccountType.PERSONAL
        and u.organization_id is not None
        and u.organization.is_active
        and u.org_role in (OrgRole.OWNER, OrgRole.ADMIN)
    )


def visible_projects(ctx: AuthContext):
    """Projects the caller has at least read access to."""
    u = ctx.user
    qs = Project.objects.select_related("owner_org")
    if not u.is_active:
        return qs.none()
    if ctx.api_key is not None:
        qs = qs.filter(pk=ctx.api_key.project_id)
    if u.account_type == AccountType.PERSONAL:
        return qs.filter(owner_user=u)
    if not u.organization.is_active:
        return qs.none()
    if u.org_role in (OrgRole.OWNER, OrgRole.ADMIN):
        return qs.filter(owner_org_id=u.organization_id)
    return qs.filter(owner_org_id=u.organization_id, members__user=u)
