import uuid

from django.db import models
from django.conf import settings

from django.db import models

class Organization(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable = False)
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    monthly_scan_quota = models.PositiveIntegerField(default = 100)
    is_active = models.BooleanField(default = True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Invitation(models.Model):
    id = models.UUIDField(primary_key=True,default = uuid.uuid4,editable=False)
    organization = models.ForeignKey(Organization,on_delete=models.CASCADE,related_name="invitation")
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,null = True,on_delete=models.SET_NULL,related_name = "send_invitation"

    )
    email = models.EmailField()
    org_role = models.CharField(max_length=50,default="member")
    token_hash = models.CharField(max_length=64,unique = True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.email} -> {self.organization}"

class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True,default = uuid.uuid4,editable=False)
    organization = models.ForeignKey(
        Organization, null=True, blank=True, on_delete=models.CASCADE, related_name="audit_logs"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="audit_entries"

    )
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=50, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields =["organization","-created_at"])]

    def __str__(self):
        return f"{self.action} by {self.actor_id}"