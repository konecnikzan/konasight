import uuid
from typing import Annotated

from pydantic import StringConstraints

from app.models.enums import Locale, MembershipRole
from app.schemas.common import Schema


class MembershipSummary(Schema):
    organization_id: uuid.UUID
    organization_name: str
    organization_slug: str
    role: MembershipRole


class MeRead(Schema):
    id: uuid.UUID
    email: str
    display_name: str | None
    locale: Locale | None
    memberships: list[MembershipSummary]


class MeUpdate(Schema):
    display_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    locale: Locale | None = None
