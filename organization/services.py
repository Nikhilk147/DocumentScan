import hashlib
import secrets
from datetime import timedelta
from django.utils import timezone
from django.utils.text import slugify

from .models import AuditLog,Organization


def audit(actor,action,*,org=None,target=None,metadata=None):
    if org is None and actor is not None:
        org = actor.organization
    AuditLog.objects.create(
        organization=org,
        actor=actor,
        action=action,
        target_type = target._meta.model_name if target is not None else "",
        target_id = target.pk if target is not None and hasattr(target.pk,"hex") else None,
        metadata = metadata or {},
    )


def invitation(name:str):
    base = slugify(name)[:40] or "org"
    slug, i = base,1
    while Organization.objects.filter(slug=slug).exists():
        i+=1
        slug = f"{base}-{i}"
    return slug

def unique_slug(name: str) -> str:
    base = slugify(name)[:40] or "org"
    slug, i = base, 1
    while Organization.objects.filter(slug=slug).exists():
        i += 1
        slug = f"{base}-{i}"
    return slug

def new_invitation_token():
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()

def hash_token(raw:str):
    return hashlib.sha256(raw.encode()).hexdigest()

INVITE_TTL = timedelta(days=7)

def invite_expiry():
    return timezone.now() + INVITE_TTL