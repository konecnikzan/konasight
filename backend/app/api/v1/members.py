import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.models import Membership
from app.models.enums import MembershipRole
from app.schemas.common import Page, PageParams, page_params
from app.schemas.invitation import InvitationCreate, InvitationCreated, InvitationRead
from app.schemas.member import MemberDepartmentRead, MemberRead, MemberUpdate
from app.security.deps import DbSession, TenantContext, require_permission
from app.security.permissions import Permission
from app.services import invitations as invitation_service
from app.services import members as member_service
from app.services.invitations import InvitationView

router = APIRouter(prefix="/members", tags=["members"])

MemberReader = Annotated[TenantContext, Depends(require_permission(Permission.MEMBERS_READ))]
MemberUpdater = Annotated[TenantContext, Depends(require_permission(Permission.MEMBERS_UPDATE))]
MemberRemover = Annotated[TenantContext, Depends(require_permission(Permission.MEMBERS_REMOVE))]
Inviter = Annotated[TenantContext, Depends(require_permission(Permission.MEMBERS_INVITE))]
Paging = Annotated[PageParams, Depends(page_params)]


def _member(m: Membership) -> MemberRead:
    return MemberRead.model_validate(m)


def _invitation(view: InvitationView) -> InvitationRead:
    inv = view.invitation
    return InvitationRead(
        id=inv.id,
        email=inv.email,
        role=MembershipRole(inv.role),
        department=MemberDepartmentRead.model_validate(view.department)
        if view.department
        else None,
        expires_at=inv.expires_at,
        created_at=inv.created_at,
        is_expired=view.is_expired,
    )


@router.get("")
def list_members(db: DbSession, ctx: MemberReader, page: Paging) -> Page[MemberRead]:
    items, total = member_service.list_members(db, ctx, page)
    return Page(
        items=[_member(m) for m in items], total=total, limit=page.limit, offset=page.offset
    )


# Declared before "/{membership_id}" routes so the static path wins.
@router.get("/invitations")
def list_invitations(db: DbSession, ctx: Inviter, page: Paging) -> Page[InvitationRead]:
    views, total = invitation_service.list_pending(db, ctx, page)
    return Page(
        items=[_invitation(v) for v in views], total=total, limit=page.limit, offset=page.offset
    )


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
def create_invitation(body: InvitationCreate, db: DbSession, ctx: Inviter) -> InvitationCreated:
    view, sent = invitation_service.create_invitation(
        db, ctx, email_address=str(body.email), role=body.role, department_id=body.department_id
    )
    return InvitationCreated(**_invitation(view).model_dump(), email_sent=sent)


@router.delete("/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invitation(invitation_id: uuid.UUID, db: DbSession, ctx: Inviter) -> Response:
    invitation_service.revoke_invitation(db, ctx, invitation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{membership_id}")
def update_member(
    membership_id: uuid.UUID, body: MemberUpdate, db: DbSession, ctx: MemberUpdater
) -> MemberRead:
    membership = member_service.update_member(
        db,
        ctx,
        membership_id,
        role=body.role,
        department_id=body.department_id,
        fields=body.model_fields_set,
    )
    return _member(membership)


@router.delete("/{membership_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(membership_id: uuid.UUID, db: DbSession, ctx: MemberRemover) -> Response:
    member_service.remove_member(db, ctx, membership_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
