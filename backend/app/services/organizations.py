import re
import secrets
import unicodedata
import uuid

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.db import set_rls_scope
from app.models import Membership, Organization, User
from app.models.enums import Locale, MembershipRole
from app.security.deps import TenantContext
from app.services import audit
from app.services.audit import AuditAction


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return slug[:60] or "org"


def _unique_slug(db: Session, name: str) -> str:
    base = slugify(name)
    candidate = base
    while db.scalar(select(exists().where(Organization.slug == candidate))):
        candidate = f"{base}-{secrets.token_hex(3)}"
    return candidate


def create_organization(
    db: Session, user: User, *, name: str, default_locale: Locale
) -> Organization:
    org_id = uuid.uuid7()
    # Scope to the new tenant before writing its rows (row-level security).
    set_rls_scope(db, organization_id=org_id, user_id=user.id)
    organization = Organization(
        id=org_id, name=name, slug=_unique_slug(db, name), default_locale=default_locale.value
    )
    db.add(organization)
    db.flush()
    db.add(Membership(organization_id=org_id, user_id=user.id, role=MembershipRole.OWNER.value))
    audit.record(
        db,
        organization_id=org_id,
        actor_user_id=user.id,
        action=AuditAction.ORG_CREATED,
        target_type="organization",
        target_id=org_id,
    )
    db.commit()
    return organization


def update_organization(
    db: Session, ctx: TenantContext, *, name: str | None, default_locale: Locale | None
) -> Organization:
    organization = ctx.organization
    changed: list[str] = []
    if name is not None and name != organization.name:
        organization.name = name
        changed.append("name")
    if default_locale is not None and default_locale.value != organization.default_locale:
        organization.default_locale = default_locale.value
        changed.append("default_locale")
    if changed:
        audit.record(
            db,
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user.id,
            action=AuditAction.ORG_UPDATED,
            target_type="organization",
            target_id=ctx.organization_id,
            metadata={"fields": changed},
        )
        db.commit()
    return organization
