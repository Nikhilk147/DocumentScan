from django.db import models

import hashlib
import secrets
import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q
from django.utils import timezone


class AccountType(models.TextChoices):
    PERSONAL = "personal", "Personal"
    ORG_ADMIN = "org_admin", "Organization admin"
    ORG_EMPLOYEE = "org_employee", "Organization employee"


class OrgRole(models.TextChoices):
    OWNER = "owner", "Owner"
    ADMIN = "admin", "Admin"
    MEMBER = "member", "Member"
    VIEWER = "viewer", "Viewer"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, username):
        # Case-insensitive login: "Me@Mail.com" and "me@mail.com" are the same account.
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": username})

    def _create(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra["is_staff"] = True
        extra["is_superuser"] = True
        return self._create(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):


    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=150, blank=True)
    account_type = models.CharField(max_length=20, choices=AccountType.choices, default=AccountType.PERSONAL)
    organization = models.ForeignKey(
        "organization.Organization", null=True, blank=True, on_delete=models.PROTECT, related_name="users"
    )
    org_role = models.CharField(max_length=10, choices=OrgRole.choices, blank=True, default="")
    created_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_users"
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Django admin access (platform admins only)
    created_at = models.DateTimeField(default=timezone.now)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="user_account_type_org_consistency",
                condition=(
                    Q(account_type=AccountType.PERSONAL, organization__isnull=True, org_role="")
                    | (
                        Q(
                            account_type__in=[AccountType.ORG_ADMIN, AccountType.ORG_EMPLOYEE],
                            organization__isnull=False,
                        )
                        & ~Q(org_role="")
                    )
                ),
            ),
        ]

    def __str__(self):
        return self.email

    @property
    def is_org_account(self):
        return self.account_type != AccountType.PERSONAL


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class ApiKey(models.Model):
    """Only the hash is stored. The raw key is shown once at creation."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="api_keys")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="api_keys")
    name = models.CharField(max_length=100, blank=True)
    prefix = models.CharField(max_length=12)
    key_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.prefix}... ({self.name or 'unnamed'})"

    @classmethod
    def generate(cls, user, project, name=""):
        raw = "dsk_" + secrets.token_urlsafe(32)
        obj = cls.objects.create(user=user, project=project, name=name, prefix=raw[:8], key_hash=hash_key(raw))
        return obj, raw

    @property
    def is_valid(self):
        return self.revoked_at is None and self.user.is_active

