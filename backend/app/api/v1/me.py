from fastapi import APIRouter
from sqlalchemy import select

from app.models import Membership, Organization
from app.models.enums import Locale, MembershipRole
from app.schemas.me import MembershipSummary, MeRead, MeUpdate
from app.security.deps import CurrentUser, DbSession
from app.services import users as user_service

router = APIRouter(prefix="/me", tags=["me"])


def _me(db: DbSession, user: CurrentUser) -> MeRead:
    # RLS scope is the user only here: the "also visible" policy exposes the
    # caller's own memberships across organizations, and nothing else.
    rows = db.execute(
        select(Membership.role, Organization)
        .join(Organization, Organization.id == Membership.organization_id)
        .where(Membership.user_id == user.id)
        .order_by(Organization.name)
    ).all()
    return MeRead(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        locale=Locale(user.locale) if user.locale else None,
        memberships=[
            MembershipSummary(
                organization_id=org.id,
                organization_name=org.name,
                organization_slug=org.slug,
                role=MembershipRole(role),
            )
            for role, org in rows
        ],
    )


@router.get("")
def get_me(db: DbSession, user: CurrentUser) -> MeRead:
    return _me(db, user)


@router.patch("")
def update_me(body: MeUpdate, db: DbSession, user: CurrentUser) -> MeRead:
    user_service.update_profile(
        db, user, display_name=body.display_name, locale=body.locale, fields=body.model_fields_set
    )
    return _me(db, user)
