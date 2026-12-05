from fastapi import APIRouter

from app.models.enums import MembershipRole
from app.schemas.invitation import InvitationAccept, InvitationAccepted
from app.security.deps import Claims, CurrentUser, DbSession
from app.services import invitations as invitation_service

router = APIRouter(prefix="/invitations", tags=["invitations"])


@router.post("/accept")
def accept_invitation(
    body: InvitationAccept, db: DbSession, user: CurrentUser, claims: Claims
) -> InvitationAccepted:
    organization, membership = invitation_service.accept_invitation(db, user, claims, body.token)
    return InvitationAccepted(
        organization_id=organization.id,
        organization_name=organization.name,
        role=MembershipRole(membership.role),
    )
