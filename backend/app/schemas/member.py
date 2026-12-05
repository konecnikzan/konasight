import uuid
from datetime import datetime

from app.models.enums import MembershipRole
from app.schemas.common import Schema


class MemberUserRead(Schema):
    id: uuid.UUID
    email: str
    display_name: str | None


class MemberDepartmentRead(Schema):
    id: uuid.UUID
    name: str


class MemberRead(Schema):
    id: uuid.UUID
    role: MembershipRole
    user: MemberUserRead
    department: MemberDepartmentRead | None
    created_at: datetime


class MemberUpdate(Schema):
    role: MembershipRole | None = None
    # Explicit null clears the department; omitting the field leaves it unchanged.
    department_id: uuid.UUID | None = None
