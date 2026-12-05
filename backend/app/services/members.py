"""Membership management and the owner-protection rules.

Rules:
* Only an owner may grant the owner role, or change or remove an owner.
* The last owner of an organization cannot be demoted or removed.
"""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import AiTool, Membership
from app.models.enums import MembershipRole
from app.schemas.common import PageParams
from app.security.deps import TenantContext
from app.services import audit
from app.services.audit import AuditAction
from app.services.departments import get_department


def list_members(db: Session, ctx: TenantContext, page: PageParams) -> tuple[list[Membership], int]:
    scoped = select(Membership).where(Membership.organization_id == ctx.organization_id)
    total = db.scalar(select(func.count()).select_from(scoped.subquery())) or 0
    items = db.scalars(
        scoped.order_by(Membership.created_at, Membership.id).limit(page.limit).offset(page.offset)
    ).all()
    return list(items), total


def _get_member(db: Session, ctx: TenantContext, membership_id: uuid.UUID) -> Membership:
    membership = db.scalar(
        select(Membership).where(
            Membership.id == membership_id, Membership.organization_id == ctx.organization_id
        )
    )
    if membership is None:
        raise NotFoundError(code="member_not_found")
    return membership


def _owner_count(db: Session, organization_id: uuid.UUID) -> int:
    # Lock owner rows so concurrent demotions cannot both pass the check.
    owners = db.scalars(
        select(Membership.id)
        .where(
            Membership.organization_id == organization_id,
            Membership.role == MembershipRole.OWNER.value,
        )
        .with_for_update()
    ).all()
    return len(owners)


def _require_owner_for(ctx: TenantContext, *roles: str) -> None:
    if MembershipRole.OWNER.value in roles and ctx.role is not MembershipRole.OWNER:
        raise ForbiddenError(code="owner_required")


def update_member(
    db: Session,
    ctx: TenantContext,
    membership_id: uuid.UUID,
    *,
    role: MembershipRole | None,
    department_id: uuid.UUID | None,
    fields: set[str],
) -> Membership:
    membership = _get_member(db, ctx, membership_id)

    if "role" in fields and role is not None and role.value != membership.role:
        _require_owner_for(ctx, membership.role, role.value)
        if (
            membership.role == MembershipRole.OWNER.value
            and _owner_count(db, ctx.organization_id) <= 1
        ):
            raise ConflictError(code="last_owner")
        audit.record(
            db,
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user.id,
            action=AuditAction.MEMBER_ROLE_CHANGED,
            target_type="membership",
            target_id=membership.id,
            metadata={"from": membership.role, "to": role.value},
        )
        membership.role = role.value

    if "department_id" in fields and department_id != membership.department_id:
        if department_id is not None:
            get_department(db, ctx, department_id)  # must belong to this tenant
        membership.department_id = department_id
        audit.record(
            db,
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user.id,
            action=AuditAction.MEMBER_DEPARTMENT_CHANGED,
            target_type="membership",
            target_id=membership.id,
            metadata={"department_id": str(department_id) if department_id else None},
        )

    db.commit()
    db.refresh(membership)
    return membership


def remove_member(db: Session, ctx: TenantContext, membership_id: uuid.UUID) -> None:
    membership = _get_member(db, ctx, membership_id)
    _require_owner_for(ctx, membership.role)
    if membership.role == MembershipRole.OWNER.value and _owner_count(db, ctx.organization_id) <= 1:
        raise ConflictError(code="last_owner")
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.MEMBER_REMOVED,
        target_type="membership",
        target_id=membership.id,
        metadata={"role": membership.role},
    )
    # Former members cannot remain internal owners of AI tools.
    db.execute(
        update(AiTool)
        .where(
            AiTool.organization_id == ctx.organization_id,
            AiTool.owner_user_id == membership.user_id,
        )
        .values(owner_user_id=None)
    )
    db.delete(membership)
    db.commit()
