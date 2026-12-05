import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.models import DiscoveredApplication
from app.models.enums import DiscoveredAppReason, DiscoveredAppStatus, IntegrationProvider
from app.schemas.common import Page, PageParams, page_params
from app.schemas.integration import (
    CatalogRef,
    CreateToolRequest,
    DiscoveredApplicationRead,
    LinkRequest,
    ToolRef,
)
from app.security.deps import DbSession, TenantContext, require_permission
from app.security.permissions import Permission
from app.services import discovered_apps
from app.services.discovered_apps import Suggestions

router = APIRouter(prefix="/discovery", tags=["discovery"])

InventoryReader = Annotated[TenantContext, Depends(require_permission(Permission.INVENTORY_READ))]
InventoryManager = Annotated[
    TenantContext, Depends(require_permission(Permission.INVENTORY_MANAGE))
]


def _read(app: DiscoveredApplication, suggestions: Suggestions) -> DiscoveredApplicationRead:
    return DiscoveredApplicationRead(
        id=app.id,
        provider=IntegrationProvider.MICROSOFT_ENTRA,
        name=app.name,
        publisher=app.publisher,
        app_id=app.app_id,
        domains=app.domains,
        reason=DiscoveredAppReason(app.reason),
        status=DiscoveredAppStatus(app.status),
        tool=ToolRef(
            id=app.ai_tool.id, name=app.ai_tool.name, archived=app.ai_tool.archived_at is not None
        )
        if app.ai_tool
        else None,
        suggested_tools=[
            ToolRef(id=t.id, name=t.name, archived=t.archived_at is not None)
            for t in suggestions.tools
        ],
        suggested_catalog=[
            CatalogRef(key=e.key, name=e.name, vendor=e.vendor, category=e.category)
            for e in suggestions.catalog
        ],
        signals=app.signals,
        first_seen_at=app.first_seen_at,
        last_seen_at=app.last_seen_at,
        removed_at=app.removed_at,
        resolved_at=app.resolved_at,
    )


def _one(
    db: DbSession, ctx: TenantContext, app: DiscoveredApplication
) -> DiscoveredApplicationRead:
    db.refresh(app)
    return _read(app, discovered_apps.suggestions(db, ctx, app))


@router.get("/applications", response_model=Page[DiscoveredApplicationRead])
def list_applications(
    db: DbSession,
    ctx: InventoryReader,
    page: Annotated[PageParams, Depends(page_params)],
    status: Annotated[DiscoveredAppStatus | None, Query()] = None,
) -> Page[DiscoveredApplicationRead]:
    rows, total = discovered_apps.list_applications(db, ctx, status, page)
    items = [_read(r, discovered_apps.suggestions(db, ctx, r)) for r in rows]
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.post("/applications/{app_id}/link", response_model=DiscoveredApplicationRead)
def link(
    app_id: uuid.UUID, body: LinkRequest, db: DbSession, ctx: InventoryManager
) -> DiscoveredApplicationRead:
    return _one(db, ctx, discovered_apps.link(db, ctx, app_id, body.ai_tool_id))


@router.post("/applications/{app_id}/create-tool", response_model=DiscoveredApplicationRead)
def create_tool(
    app_id: uuid.UUID, body: CreateToolRequest, db: DbSession, ctx: InventoryManager
) -> DiscoveredApplicationRead:
    app = discovered_apps.create_tool(db, ctx, app_id, allow_similar=body.allow_similar)
    return _one(db, ctx, app)


@router.post("/applications/{app_id}/ignore", response_model=DiscoveredApplicationRead)
def ignore(app_id: uuid.UUID, db: DbSession, ctx: InventoryManager) -> DiscoveredApplicationRead:
    return _one(db, ctx, discovered_apps.ignore(db, ctx, app_id))


@router.post("/applications/{app_id}/reopen", response_model=DiscoveredApplicationRead)
def reopen(app_id: uuid.UUID, db: DbSession, ctx: InventoryManager) -> DiscoveredApplicationRead:
    return _one(db, ctx, discovered_apps.reopen(db, ctx, app_id))
