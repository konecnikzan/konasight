import uuid
from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints

from app.models.enums import Locale, MembershipRole
from app.schemas.common import Schema

OrganizationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)
]


class OrganizationCreate(Schema):
    name: OrganizationName
    default_locale: Locale = Locale.EN


class OrganizationUpdate(Schema):
    name: OrganizationName | None = None
    default_locale: Locale | None = None


class OrganizationRead(Schema):
    id: uuid.UUID
    name: str
    slug: str
    default_locale: Locale
    created_at: datetime


class CurrentOrganizationRead(OrganizationRead):
    role: MembershipRole
    permissions: list[str]
