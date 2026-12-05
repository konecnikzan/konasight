"""Reviewing applications found by integrations: link, add, ignore, reopen.

Decisions never delete evidence. Ignoring an application stops future evidence
from being recorded for it; observations already recorded stay.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.catalog import CatalogEntry, get_catalog
from app.core.errors import ConflictError, NotFoundError
from app.models import AiTool, DiscoveredApplication, DiscoveryIntegration
from app.models.enums import ApprovalStatus, DiscoveredAppStatus, DiscoverySource
from app.schemas.common import PageParams
from app.security.deps import TenantContext
from app.services import audit, inventory
from app.services.audit import AuditAction
from app.services.discovery_sync import record_evidence

_OPEN = (DiscoveredAppStatus.PENDING_REVIEW.value, DiscoveredAppStatus.IGNORED.value)


@dataclass(frozen=True)
class Suggestions:
    tools: list[AiTool]
    catalog: list[CatalogEntry]


def list_applications(
    db: Session, ctx: TenantContext, status: DiscoveredAppStatus | None, page: PageParams
) -> tuple[list[DiscoveredApplication], int]:
    query = select(DiscoveredApplication).where(
        DiscoveredApplication.organization_id == ctx.organization_id
    )
    if status is not None:
        query = query.where(DiscoveredApplication.status == status.value)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(
            DiscoveredApplication.removed_at.is_not(None),
            DiscoveredApplication.name,
        )
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return list(rows), total


def suggestions(db: Session, ctx: TenantContext, app: DiscoveredApplication) -> Suggestions:
    ids: list[uuid.UUID] = []
    for raw in app.suggestions.get("tool_ids", []):
        try:
            ids.append(uuid.UUID(raw))
        except ValueError:
            continue
    tools = (
        db.scalars(
            select(AiTool).where(AiTool.organization_id == ctx.organization_id, AiTool.id.in_(ids))
        ).all()
        if ids
        else []
    )
    catalog = get_catalog()
    entries = [e for k in app.suggestions.get("catalog_keys", []) if (e := catalog.get(k))]
    return Suggestions(tools=list(tools), catalog=entries)


def _get(db: Session, ctx: TenantContext, app_id: uuid.UUID) -> DiscoveredApplication:
    app = db.scalar(
        select(DiscoveredApplication).where(
            DiscoveredApplication.id == app_id,
            DiscoveredApplication.organization_id == ctx.organization_id,
        )
    )
    if app is None:
        raise NotFoundError(code="discovered_app_not_found")
    return app


def _source(db: Session, app: DiscoveredApplication) -> DiscoverySource:
    integration = db.get(DiscoveryIntegration, app.integration_id)
    if integration is None:  # cannot happen: FK with cascade
        raise NotFoundError(code="discovered_app_not_found")
    return DiscoverySource(integration.provider)


def _link(db: Session, ctx: TenantContext, app: DiscoveredApplication, tool: AiTool) -> None:
    now = datetime.now(UTC)
    app.status = DiscoveredAppStatus.LINKED.value
    app.ai_tool_id = tool.id
    app.resolved_by_user_id = ctx.user.id
    app.resolved_at = now
    db.flush()
    if app.removed_at is None:
        record_evidence(
            db, app, source=_source(db, app), observed_at=now, recorded_by_user_id=ctx.user.id
        )
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.DISCOVERED_APP_LINKED,
        target_type="discovered_application",
        target_id=app.id,
        metadata={"application": app.name, "ai_tool_id": str(tool.id)},
    )


def link(
    db: Session, ctx: TenantContext, app_id: uuid.UUID, tool_id: uuid.UUID
) -> DiscoveredApplication:
    app = _get(db, ctx, app_id)
    if app.status not in _OPEN:
        raise ConflictError(code="discovered_app_already_linked")
    tool = inventory.get_tool(db, ctx, tool_id)
    _link(db, ctx, app, tool)
    db.commit()
    return app


def create_tool(
    db: Session, ctx: TenantContext, app_id: uuid.UUID, *, allow_similar: bool
) -> DiscoveredApplication:
    """Add the application to the inventory as a new tool (needs review), then link it."""
    app = _get(db, ctx, app_id)
    if app.status not in _OPEN:
        raise ConflictError(code="discovered_app_already_linked")
    catalog_keys = app.suggestions.get("catalog_keys", [])
    entry = get_catalog().get(catalog_keys[0]) if len(catalog_keys) == 1 else None
    name = entry.name if entry else app.name
    vendor = entry.vendor if entry else app.publisher
    matches = inventory.discovered_tool_matches(
        db, ctx.organization_id, name=name, entry=entry, vendor=vendor
    )
    exact = [m for m in matches if m.exact]
    if exact:
        raise ConflictError(code="duplicate_tool", details=inventory.match_details(exact))
    if matches and not allow_similar:
        raise ConflictError(code="possible_duplicate", details=inventory.match_details(matches))
    tool = inventory.create_discovered_tool(
        db,
        ctx.organization_id,
        name=name,
        entry=entry,
        vendor=vendor,
        source=_source(db, app),
        actor_user_id=ctx.user.id,
        approval_status=ApprovalStatus.NEEDS_REVIEW,
    )
    _link(db, ctx, app, tool)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(code="duplicate_tool") from exc
    return app


def ignore(db: Session, ctx: TenantContext, app_id: uuid.UUID) -> DiscoveredApplication:
    app = _get(db, ctx, app_id)
    if app.status == DiscoveredAppStatus.IGNORED.value:
        return app
    app.status = DiscoveredAppStatus.IGNORED.value
    app.resolved_by_user_id = ctx.user.id
    app.resolved_at = datetime.now(UTC)
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.DISCOVERED_APP_IGNORED,
        target_type="discovered_application",
        target_id=app.id,
        metadata={"application": app.name},
    )
    db.commit()
    return app


def reopen(db: Session, ctx: TenantContext, app_id: uuid.UUID) -> DiscoveredApplication:
    app = _get(db, ctx, app_id)
    if app.status != DiscoveredAppStatus.IGNORED.value:
        raise ConflictError(code="discovered_app_not_ignored")
    app.status = DiscoveredAppStatus.PENDING_REVIEW.value
    app.ai_tool_id = None
    app.resolved_by_user_id = None
    app.resolved_at = None
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.DISCOVERED_APP_REOPENED,
        target_type="discovered_application",
        target_id=app.id,
        metadata={"application": app.name},
    )
    db.commit()
    return app
