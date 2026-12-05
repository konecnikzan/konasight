import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.catalog import get_catalog
from app.models import AiTool, DiscoveryObservation
from app.models.enums import (
    AiToolCategory,
    AiToolType,
    ApprovalStatus,
    Confidence,
    DiscoverySource,
    ObservationType,
)
from app.schemas.ai_tool import (
    AiToolAliasRead,
    AiToolCreate,
    AiToolListItem,
    AiToolRead,
    AiToolUpdate,
    AliasCreate,
    CatalogEntryRead,
    ObservationRead,
    ToolSort,
    ToolState,
)
from app.schemas.common import Page, PageParams, page_params
from app.schemas.member import MemberDepartmentRead, MemberUserRead
from app.security.deps import DbSession, TenantContext, require_permission
from app.security.permissions import Permission
from app.services import inventory
from app.services.inventory import ToolFilters, ToolRow

router = APIRouter(prefix="/ai-tools", tags=["ai-tools"])

InventoryReader = Annotated[TenantContext, Depends(require_permission(Permission.INVENTORY_READ))]
InventoryManager = Annotated[
    TenantContext, Depends(require_permission(Permission.INVENTORY_MANAGE))
]


def list_item(row: ToolRow) -> AiToolListItem:
    tool = row.tool
    return AiToolListItem(
        id=tool.id,
        name=tool.name,
        vendor=tool.vendor,
        category=AiToolCategory(tool.category),
        tool_type=AiToolType(tool.tool_type),
        approval_status=ApprovalStatus(tool.approval_status),
        department=MemberDepartmentRead.model_validate(tool.department)
        if tool.department
        else None,
        sources=[DiscoverySource(s) for s in row.sources],
        observation_count=row.observation_count,
        first_observed_at=tool.first_observed_at,
        last_observed_at=tool.last_observed_at,
        archived_at=tool.archived_at,
        created_at=tool.created_at,
    )


def _detail(db: DbSession, ctx: TenantContext, tool: AiTool) -> AiToolRead:
    row = inventory.get_tool_row(db, ctx, tool.id)
    return AiToolRead(
        **list_item(row).model_dump(),
        description=tool.description,
        website=tool.website,
        catalog_key=tool.catalog_key,
        business_purpose=tool.business_purpose,
        notes=tool.notes,
        owner=MemberUserRead.model_validate(tool.owner) if tool.owner else None,
        aliases=[
            AiToolAliasRead.model_validate(a) for a in inventory.list_aliases(db, ctx, tool.id)
        ],
        updated_at=tool.updated_at,
    )


def _observation(o: DiscoveryObservation) -> ObservationRead:
    return ObservationRead(
        id=o.id,
        source=DiscoverySource(o.source),
        observation_type=ObservationType(o.observation_type),
        confidence=Confidence(o.confidence),
        observed_at=o.observed_at,
        external_id=o.external_id,
        subject_user=MemberUserRead.model_validate(o.subject_user) if o.subject_user else None,
        recorded_by=MemberUserRead.model_validate(o.recorded_by) if o.recorded_by else None,
        evidence=o.evidence,
    )


@router.get("/catalog")
def search_catalog(
    _: InventoryReader,
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[CatalogEntryRead]:
    return [
        CatalogEntryRead(**entry.model_dump(exclude={"aliases"}))
        for entry in get_catalog().search(q, limit)
    ]


@router.get("")
def list_tools(
    db: DbSession,
    ctx: InventoryReader,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    category: Annotated[list[AiToolCategory] | None, Query()] = None,
    approval_status: Annotated[list[ApprovalStatus] | None, Query()] = None,
    tool_type: AiToolType | None = None,
    department_id: uuid.UUID | None = None,
    source: DiscoverySource | None = None,
    state: ToolState = ToolState.ACTIVE,
    sort: ToolSort = ToolSort.NAME,
) -> Page[AiToolListItem]:
    filters = ToolFilters(
        q=q,
        categories=category or [],
        approval_statuses=approval_status or [],
        tool_type=tool_type,
        department_id=department_id,
        source=source,
        state=state,
        sort=sort,
    )
    rows, total = inventory.list_tools(db, ctx, filters, page)
    return Page(
        items=[list_item(r) for r in rows], total=total, limit=page.limit, offset=page.offset
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_tool(body: AiToolCreate, db: DbSession, ctx: InventoryManager) -> AiToolRead:
    return _detail(db, ctx, inventory.create_tool(db, ctx, body))


@router.get("/{tool_id}")
def get_tool(tool_id: uuid.UUID, db: DbSession, ctx: InventoryReader) -> AiToolRead:
    return _detail(db, ctx, inventory.get_tool(db, ctx, tool_id))


@router.patch("/{tool_id}")
def update_tool(
    tool_id: uuid.UUID, body: AiToolUpdate, db: DbSession, ctx: InventoryManager
) -> AiToolRead:
    return _detail(db, ctx, inventory.update_tool(db, ctx, tool_id, body))


@router.post("/{tool_id}/archive")
def archive_tool(tool_id: uuid.UUID, db: DbSession, ctx: InventoryManager) -> AiToolRead:
    return _detail(db, ctx, inventory.set_archived(db, ctx, tool_id, True))


@router.post("/{tool_id}/restore")
def restore_tool(tool_id: uuid.UUID, db: DbSession, ctx: InventoryManager) -> AiToolRead:
    return _detail(db, ctx, inventory.set_archived(db, ctx, tool_id, False))


@router.post("/{tool_id}/aliases", status_code=status.HTTP_201_CREATED)
def add_alias(
    tool_id: uuid.UUID, body: AliasCreate, db: DbSession, ctx: InventoryManager
) -> AiToolAliasRead:
    alias = inventory.add_alias(db, ctx, tool_id, kind=body.kind, value=body.value)
    return AiToolAliasRead.model_validate(alias)


@router.delete("/{tool_id}/aliases/{alias_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_alias(
    tool_id: uuid.UUID, alias_id: uuid.UUID, db: DbSession, ctx: InventoryManager
) -> Response:
    inventory.remove_alias(db, ctx, tool_id, alias_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{tool_id}/observations")
def list_observations(
    tool_id: uuid.UUID,
    db: DbSession,
    ctx: InventoryReader,
    page: Annotated[PageParams, Depends(page_params)],
) -> Page[ObservationRead]:
    items, total = inventory.list_observations(db, ctx, tool_id, page)
    return Page(
        items=[_observation(o) for o in items], total=total, limit=page.limit, offset=page.offset
    )
