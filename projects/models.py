from django.db import models
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Project(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    owner_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="personal_projects"
    )
    owner_org = models.ForeignKey(
        "organization.Organization",null=True,blank=True,on_delete=models.CASCADE,related_name="projects"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                name="project_exactly_one_owner",
                condition = (
                    Q(owner_user__isnull=False,owner_org__isnull=True)
                     | Q(owner_user__isnull=True, owner_org__isnull=False)
                ),
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def owner_label(self):
        return f"{self.owner_org}" if self.owner_org_id else f"user:{self.owner_user}"

class ProjectMember(models.Model):
    class Access(models.TextChoices):
        READ = "read", "Read"
        WRITE = "write", "Write"
        MANAGE = "manage", "Manage"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="project_access")
    access = models.CharField(max_length=10, choices=Access.choices, default=Access.READ)

    class Meta:
        unique_together = [("project", "user")]

    def __str__(self):
        return f"{self.user} -> {self.project} ({self.access})"
