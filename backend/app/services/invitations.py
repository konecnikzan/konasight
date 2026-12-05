"""Invitations: creation, revocation and acceptance.

Tokens are 256-bit random values; only their SHA-256 hash is stored. Acceptance
requires the authenticated user's *verified* email to match the invitation.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import set_rls_scope
from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.models import Department, Invitation, Membership, Organization, User
from app.models.enums import Locale, MembershipRole, locale_path
from app.schemas.common import PageParams
from app.security.deps import TenantContext
from app.security.jwt import AuthClaims
from app.services import audit, email
from app.services.audit import AuditAction
from app.services.departments import get_department


class InvitationGoneError(AppError):
    status_code = 410
    code = "invitation_unavailable"
    message = "This invitation is no longer valid."


@dataclass(frozen=True, slots=True)
class InvitationView:
    invitation: Invitation
    department: Department | None

    @property
    def is_expired(self) -> bool:
        return self.invitation.expires_at <= datetime.now(UTC)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _pending(organization_id: uuid.UUID) -> Select[Invitation]:
    return select(Invitation).where(
        Invitation.organization_id == organization_id,
        Invitation.accepted_at.is_(None),
        Invitation.revoked_at.is_(None),
    )


def list_pending(
    db: Session, ctx: TenantContext, page: PageParams
) -> tuple[list[InvitationView], int]:
    pending = _pending(ctx.organization_id)
    total = db.scalar(select(func.count()).select_from(pending.subquery())) or 0
    rows = db.execute(
        pending.add_columns(Department)
        .outerjoin(
            Department,
            (Department.id == Invitation.department_id)
            & (Department.organization_id == ctx.organization_id),
        )
        .order_by(Invitation.created_at.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return [InvitationView(inv, dept) for inv, dept in rows], total


def create_invitation(
    db: Session,
    ctx: TenantContext,
    *,
    email_address: str,
    role: MembershipRole,
    department_id: uuid.UUID | None,
) -> tuple[InvitationView, bool]:
    if role is MembershipRole.OWNER and ctx.role is not MembershipRole.OWNER:
        raise ForbiddenError(code="owner_required")

    normalized = email_address.strip().lower()
    department = get_department(db, ctx, department_id) if department_id else None

    already_member = db.scalar(
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.organization_id == ctx.organization_id, func.lower(User.email) == normalized
        )
    )
    if already_member is not None:
        raise ConflictError(code="already_member")

    now = datetime.now(UTC)
    existing = db.scalar(
        _pending(ctx.organization_id)
        .where(func.lower(Invitation.email) == normalized)
        .with_for_update()
    )
    if existing is not None:
        if existing.expires_at > now:
            raise ConflictError(code="invitation_pending")
        existing.revoked_at = now  # expired: replace it with a fresh invitation
        db.flush()

    token = secrets.token_urlsafe(32)
    invitation = Invitation(
        organization_id=ctx.organization_id,
        email=normalized,
        role=role.value,
        department_id=department.id if department else None,
        token_hash=hash_token(token),
        invited_by_user_id=ctx.user.id,
        expires_at=now + timedelta(hours=get_settings().invitation_ttl_hours),
    )
    db.add(invitation)
    db.flush()
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.MEMBER_INVITED,
        target_type="invitation",
        target_id=invitation.id,
        metadata={"role": role.value},
    )
    db.commit()

    sent = _send_invitation_email(ctx.organization, ctx.user, invitation, token)
    return InvitationView(invitation, department), sent


def _send_invitation_email(
    organization: Organization, inviter: User, invitation: Invitation, token: str
) -> bool:
    locale = Locale(organization.default_locale)
    base_url = get_settings().app_base_url.rstrip("/")
    subject, body = email.render(
        "invitation",
        locale,
        organization_name=organization.name,
        inviter_name=inviter.display_name or inviter.email,
        accept_url=f"{base_url}{locale_path(locale, f'/invite/{token}')}",
        expires_at=invitation.expires_at.astimezone(UTC).strftime(
            "%Y-%m-%d %H:%M"
        ),  # "(UTC)" in template
    )
    return email.send_email(to=invitation.email, subject=subject, body=body)


def revoke_invitation(db: Session, ctx: TenantContext, invitation_id: uuid.UUID) -> None:
    invitation = db.scalar(_pending(ctx.organization_id).where(Invitation.id == invitation_id))
    if invitation is None:
        raise NotFoundError(code="invitation_not_found")
    if invitation.role == MembershipRole.OWNER.value and ctx.role is not MembershipRole.OWNER:
        raise ForbiddenError(code="owner_required")
    invitation.revoked_at = datetime.now(UTC)
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.INVITATION_REVOKED,
        target_type="invitation",
        target_id=invitation.id,
    )
    db.commit()


def accept_invitation(
    db: Session, user: User, claims: AuthClaims, token: str
) -> tuple[Organization, Membership]:
    token_hash = hash_token(token)
    organization_id = db.scalar(
        text("SELECT public.invitation_organization_id(:h)"), {"h": token_hash}
    )
    if organization_id is None:
        raise NotFoundError(code="invitation_not_found")

    set_rls_scope(db, organization_id=organization_id, user_id=user.id)
    invitation = db.scalar(
        select(Invitation)
        .where(Invitation.token_hash == token_hash, Invitation.organization_id == organization_id)
        .with_for_update()
    )
    if invitation is None:
        raise NotFoundError(code="invitation_not_found")
    if invitation.accepted_at is not None or invitation.revoked_at is not None:
        raise InvitationGoneError()
    if invitation.expires_at <= datetime.now(UTC):
        raise InvitationGoneError(code="invitation_expired")
    if not claims.email_verified:
        raise ForbiddenError(code="email_not_verified")
    if claims.email != invitation.email.lower():
        raise ForbiddenError(code="invitation_email_mismatch")

    existing = db.scalar(
        select(Membership).where(
            Membership.organization_id == organization_id, Membership.user_id == user.id
        )
    )
    if existing is not None:
        raise ConflictError(code="already_member")

    membership = Membership(
        organization_id=organization_id,
        user_id=user.id,
        role=invitation.role,
        department_id=invitation.department_id,
    )
    db.add(membership)
    invitation.accepted_at = datetime.now(UTC)
    db.flush()
    audit.record(
        db,
        organization_id=organization_id,
        actor_user_id=user.id,
        action=AuditAction.MEMBER_JOINED,
        target_type="membership",
        target_id=membership.id,
        metadata={"invitation_id": str(invitation.id), "role": invitation.role},
    )
    db.commit()
    organization = db.get_one(Organization, organization_id)
    return organization, membership
