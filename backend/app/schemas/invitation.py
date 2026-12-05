import uuid
from datetime import datetime
from typing import Annotated

from pydantic import EmailStr, StringConstraints

from app.models.enums import MembershipRole
from app.schemas.common import Schema
from app.schemas.member import MemberDepartmentRead


class InvitationCreate(Schema):
    email: EmailStr
    role: MembershipRole
    department_id: uuid.UUID | None = None


class InvitationRead(Schema):
    id: uuid.UUID
    email: str
    role: MembershipRole
    department: MemberDepartmentRead | None
    expires_at: datetime
    created_at: datetime
    is_expired: bool


class InvitationCreated(InvitationRead):
    email_sent: bool


class InvitationAccept(Schema):
    token: Annotated[str, StringConstraints(min_length=20, max_length=200)]


class InvitationAccepted(Schema):
    organization_id: uuid.UUID
    organization_name: str
    role: MembershipRole
