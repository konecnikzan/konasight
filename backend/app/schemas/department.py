import uuid
from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints

from app.schemas.common import Schema

DepartmentName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class DepartmentCreate(Schema):
    name: DepartmentName


class DepartmentUpdate(Schema):
    name: DepartmentName


class DepartmentRead(Schema):
    id: uuid.UUID
    name: str
    member_count: int
    created_at: datetime
