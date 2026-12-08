from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from organization.models import Organization
from organization.services import audit, unique_slug

from .models import AccountType, OrgRole, User

TOKEN_SALT = "docuscan.auth"
TOKEN_TTL_SECONDS = 12 * 3600


class ServiceError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def account_type_for_role(role: str) -> str:
    return AccountType.ORG_ADMIN if role in (OrgRole.OWNER, OrgRole.ADMIN) else AccountType.ORG_EMPLOYEE


def _check_credentials(email: str, password: str) -> str:
    email = (email or "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        raise ServiceError("Enter a valid email address.", 422)
    try:
        validate_password(password)
    except ValidationError as exc:
        raise ServiceError(" ".join(exc.messages), 422)
    if User.objects.filter(email=email).exists():
        raise ServiceError("An account with this email already exists.", 409)
    return email


@transaction.atomic
def register_personal(email, password, name=""):
    email = _check_credentials(email, password)
    user = User.objects.create_user(email, password, name=name)
    audit(user, "auth.register_personal", target=user)
    return user


@transaction.atomic
def register_org(org_name, email, password, name=""):
    if not org_name.strip():
        raise ServiceError("Organization name is required.", 422)
    email = _check_credentials(email, password)
    org = Organization.objects.create(name=org_name.strip(), slug=unique_slug(org_name))
    user = User.objects.create_user(
        email, password, name=name, account_type=AccountType.ORG_ADMIN, organization=org, org_role=OrgRole.OWNER
    )
    audit(user, "org.register", org=org, target=org)
    return user, org


def issue_token(user: User) -> str:
    return signing.dumps({"uid": str(user.pk)}, salt=TOKEN_SALT)


def read_token(token: str):
    try:
        data = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_TTL_SECONDS)
    except signing.BadSignature:
        return None
    return User.objects.select_related("organization").filter(pk=data["uid"], is_active=True).first()
