import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import Field, StringConstraints

from app.models.enums import (
    AiToolCategory,
    AiToolType,
    AliasKind,
    AliasSource,
    ApprovalStatus,
    Confidence,
    DiscoverySource,
    ObservationType,
)
from app.schemas.common import Schema
from app.schemas.member import MemberDepartmentRead, MemberUserRead

ToolName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Website = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
AliasValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class ToolSort(StrEnum):
    NAME = "name"
    LAST_OBSERVED = "last_observed"
    CREATED = "created"


class ToolState(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class CatalogEntryRead(Schema):
    key: str
    name: str
    vendor: str
    category: AiToolCategory
    tool_type: AiToolType
    website: str
    domains: list[str]


class AiToolCreate(Schema):
    name: ToolName
    vendor: ShortText | None = None
    description: LongText | None = None
    category: AiToolCategory
    tool_type: AiToolType = AiToolType.STANDALONE
    website: Website | None = None
    catalog_key: str | None = Field(default=None, max_length=64)
    approval_status: ApprovalStatus = ApprovalStatus.NEEDS_REVIEW
    business_purpose: LongText | None = None
    notes: LongText | None = None
    department_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    # Set after the user has reviewed similarly named tools and confirmed this is new.
    allow_similar: bool = False


class AiToolUpdate(Schema):
    """Partial update: omitted fields are unchanged; explicit null clears optional fields."""

    name: ToolName | None = None
    vendor: ShortText | None = None
    description: LongText | None = None
    category: AiToolCategory | None = None
    tool_type: AiToolType | None = None
    website: Website | None = None
    approval_status: ApprovalStatus | None = None
    business_purpose: LongText | None = None
    notes: LongText | None = None
    department_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None


class AiToolListItem(Schema):
    id: uuid.UUID
    name: str
    vendor: str | None
    category: AiToolCategory
    tool_type: AiToolType
    approval_status: ApprovalStatus
    department: MemberDepartmentRead | None
    sources: list[DiscoverySource]
    observation_count: int
    first_observed_at: datetime | None
    last_observed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime


class AiToolAliasRead(Schema):
    id: uuid.UUID
    kind: AliasKind
    value: str
    display_value: str
    source: AliasSource


class AiToolRead(AiToolListItem):
    description: str | None
    website: str | None
    catalog_key: str | None
    business_purpose: str | None
    notes: str | None
    owner: MemberUserRead | None
    aliases: list[AiToolAliasRead]
    updated_at: datetime


class AliasCreate(Schema):
    kind: AliasKind
    value: AliasValue


class ObservationRead(Schema):
    id: uuid.UUID
    source: DiscoverySource
    observation_type: ObservationType
    confidence: Confidence
    observed_at: datetime
    external_id: str | None
    subject_user: MemberUserRead | None
    recorded_by: MemberUserRead | None
    evidence: dict[str, Any]


class InventorySummary(Schema):
    """Counts over non-archived tools. Contains no usage metrics: no usage source exists yet."""

    total: int
    by_approval_status: dict[ApprovalStatus, int]
    by_category: dict[AiToolCategory, int]
    added_last_30_days: int
    recent: list[AiToolListItem]
