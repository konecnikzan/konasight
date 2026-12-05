"""The unified AI inventory: tools, their identifying aliases, and discovery evidence.

Manual entries use the same model as integration-discovered tools: every manual
entry is recorded as a ``manual_entry`` observation from the ``manual`` source.
Tools are archived rather than deleted so evidence is never lost.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Select, distinct, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.catalog import CatalogEntry, get_catalog
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.models import AiTool, AiToolAlias, DiscoveryObservation, Membership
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
from app.schemas.ai_tool import AiToolCreate, AiToolUpdate, ToolSort, ToolState
from app.schemas.common import PageParams
from app.security.deps import TenantContext
from app.services import audit
from app.services.audit import AuditAction
from app.services.departments import get_department
from app.services.matching import MatchCandidate, find_matches
from app.services.normalization import name_key, normalize_domain

# --- Reading -------------------------------------------------------------------


@dataclass(frozen=True)
class ToolRow:
    tool: AiTool
    sources: list[str]
    observation_count: int


@dataclass(frozen=True)
class ToolFilters:
    q: str | None = None
    categories: list[AiToolCategory] = field(default_factory=list)
    approval_statuses: list[ApprovalStatus] = field(default_factory=list)
    tool_type: AiToolType | None = None
    department_id: uuid.UUID | None = None
    source: DiscoverySource | None = None
    state: ToolState = ToolState.ACTIVE
    sort: ToolSort = ToolSort.NAME


def _evidence_columns(organization_id: uuid.UUID) -> tuple[Any, Any]:
    scope = (
        DiscoveryObservation.ai_tool_id == AiTool.id,
        DiscoveryObservation.organization_id == organization_id,
    )
    count = (
        select(func.count(DiscoveryObservation.id))
        .where(*scope)
        .correlate(AiTool)
        .scalar_subquery()
    )
    sources = (
        select(func.array_agg(distinct(DiscoveryObservation.source)))
        .where(*scope)
        .correlate(AiTool)
        .scalar_subquery()
    )
    return count, sources


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filtered(ctx: TenantContext, filters: ToolFilters) -> Select[AiTool]:
    query = select(AiTool).where(AiTool.organization_id == ctx.organization_id)
    if filters.state is ToolState.ACTIVE:
        query = query.where(AiTool.archived_at.is_(None))
    else:
        query = query.where(AiTool.archived_at.is_not(None))
    if filters.q:
        pattern = f"%{_escape_like(filters.q.strip())}%"
        query = query.where(
            AiTool.name.ilike(pattern, escape="\\") | AiTool.vendor.ilike(pattern, escape="\\")
        )
    if filters.categories:
        query = query.where(AiTool.category.in_([c.value for c in filters.categories]))
    if filters.approval_statuses:
        query = query.where(
            AiTool.approval_status.in_([s.value for s in filters.approval_statuses])
        )
    if filters.tool_type:
        query = query.where(AiTool.tool_type == filters.tool_type.value)
    if filters.department_id:
        query = query.where(AiTool.department_id == filters.department_id)
    if filters.source:
        query = query.where(
            select(DiscoveryObservation.id)
            .where(
                DiscoveryObservation.ai_tool_id == AiTool.id,
                DiscoveryObservation.organization_id == ctx.organization_id,
                DiscoveryObservation.source == filters.source.value,
            )
            .exists()
        )
    return query


def _ordering(sort: ToolSort) -> list[Any]:
    if sort is ToolSort.LAST_OBSERVED:
        return [AiTool.last_observed_at.desc().nulls_last(), AiTool.id]
    if sort is ToolSort.CREATED:
        return [AiTool.created_at.desc(), AiTool.id]
    return [func.lower(AiTool.name), AiTool.id]


def list_tools(
    db: Session, ctx: TenantContext, filters: ToolFilters, page: PageParams
) -> tuple[list[ToolRow], int]:
    base = _filtered(ctx, filters)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    count, sources = _evidence_columns(ctx.organization_id)
    rows = db.execute(
        base.add_columns(count, sources)
        .order_by(*_ordering(filters.sort))
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return [ToolRow(tool, sorted(srcs or []), int(n)) for tool, n, srcs in rows], total


def get_tool(db: Session, ctx: TenantContext, tool_id: uuid.UUID) -> AiTool:
    tool = db.scalar(
        select(AiTool).where(AiTool.id == tool_id, AiTool.organization_id == ctx.organization_id)
    )
    if tool is None:
        raise NotFoundError(code="ai_tool_not_found")
    return tool


def get_tool_row(db: Session, ctx: TenantContext, tool_id: uuid.UUID) -> ToolRow:
    tool = get_tool(db, ctx, tool_id)
    count, sources = _evidence_columns(ctx.organization_id)
    n, srcs = db.execute(
        select(count, sources).select_from(AiTool).where(AiTool.id == tool.id)
    ).one()
    return ToolRow(tool, sorted(srcs or []), int(n))


def list_aliases(db: Session, ctx: TenantContext, tool_id: uuid.UUID) -> list[AiToolAlias]:
    return list(
        db.scalars(
            select(AiToolAlias)
            .where(
                AiToolAlias.organization_id == ctx.organization_id,
                AiToolAlias.ai_tool_id == tool_id,
            )
            .order_by(AiToolAlias.kind, AiToolAlias.value)
        ).all()
    )


def list_observations(
    db: Session, ctx: TenantContext, tool_id: uuid.UUID, page: PageParams
) -> tuple[list[DiscoveryObservation], int]:
    get_tool(db, ctx, tool_id)
    scoped = select(DiscoveryObservation).where(
        DiscoveryObservation.organization_id == ctx.organization_id,
        DiscoveryObservation.ai_tool_id == tool_id,
    )
    total = db.scalar(select(func.count()).select_from(scoped.subquery())) or 0
    items = db.scalars(
        scoped.order_by(DiscoveryObservation.observed_at.desc(), DiscoveryObservation.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return list(items), total


@dataclass(frozen=True)
class Summary:
    total: int
    by_approval_status: dict[str, int]
    by_category: dict[str, int]
    added_last_30_days: int
    recent: list[ToolRow]


def summary(db: Session, ctx: TenantContext) -> Summary:
    active = (AiTool.organization_id == ctx.organization_id, AiTool.archived_at.is_(None))

    def grouped(column: Any) -> dict[str, int]:
        rows = db.execute(select(column, func.count()).where(*active).group_by(column)).all()
        return {value: int(n) for value, n in rows}

    by_status = grouped(AiTool.approval_status)
    since = datetime.now(UTC) - timedelta(days=30)
    added = db.scalar(select(func.count()).where(*active, AiTool.created_at >= since)) or 0
    recent, _ = list_tools(
        db, ctx, ToolFilters(sort=ToolSort.CREATED), PageParams(limit=5, offset=0)
    )
    return Summary(
        total=sum(by_status.values()),
        by_approval_status=by_status,
        by_category=grouped(AiTool.category),
        added_last_30_days=added,
        recent=recent,
    )


# --- Validation helpers ----------------------------------------------------------


def _require_member(db: Session, ctx: TenantContext, user_id: uuid.UUID) -> None:
    exists = db.scalar(
        select(Membership.id).where(
            Membership.organization_id == ctx.organization_id, Membership.user_id == user_id
        )
    )
    if exists is None:
        raise UnprocessableError(code="owner_not_member")


def _website_domain(website: str | None) -> str | None:
    if not website:
        return None
    domain = normalize_domain(website)
    if domain is None:
        raise UnprocessableError(code="invalid_website")
    return domain


def _require_name_key(name: str) -> str:
    key = name_key(name)
    if not key:
        raise UnprocessableError(code="invalid_tool_name")
    return key


def match_details(matches: list[MatchCandidate]) -> dict[str, Any]:
    return {
        "matches": [
            {
                "id": str(m.tool.id),
                "name": m.tool.name,
                "reason": m.reason.value,
                "archived": m.tool.archived_at is not None,
            }
            for m in matches
        ]
    }


def _require_active(tool: AiTool) -> None:
    if tool.archived_at is not None:
        raise ConflictError(code="ai_tool_archived")


def _commit(db: Session, *, conflict_code: str = "duplicate_tool") -> None:
    """Commit; a unique-alias race surfaces as a conflict instead of a 500."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(code=conflict_code) from exc


# --- Creating --------------------------------------------------------------------


@dataclass(frozen=True)
class _Alias:
    kind: AliasKind
    value: str
    display: str
    source: AliasSource


def _initial_aliases(name: str, domain: str | None, entry: CatalogEntry | None) -> list[_Alias]:
    aliases = [_Alias(AliasKind.NAME, name_key(name), name, AliasSource.TOOL)]
    if domain:
        aliases.append(_Alias(AliasKind.DOMAIN, domain, domain, AliasSource.TOOL))
    if entry:
        for alias_name in (entry.name, *entry.aliases):
            aliases.append(
                _Alias(AliasKind.NAME, name_key(alias_name), alias_name, AliasSource.CATALOG)
            )
        for catalog_domain in entry.domains:
            aliases.append(
                _Alias(AliasKind.DOMAIN, catalog_domain, catalog_domain, AliasSource.CATALOG)
            )
    unique: dict[tuple[AliasKind, str], _Alias] = {}
    for alias in aliases:
        unique.setdefault((alias.kind, alias.value), alias)  # first (tool-derived) wins
    return list(unique.values())


def _insert_with_aliases(db: Session, tool: AiTool, aliases: list[_Alias]) -> None:
    db.add(tool)
    db.flush()
    for alias in aliases:
        db.add(
            AiToolAlias(
                organization_id=tool.organization_id,
                ai_tool_id=tool.id,
                kind=alias.kind.value,
                value=alias.value,
                display_value=alias.display,
                source=alias.source.value,
            )
        )


def _discovered_aliases(name: str, entry: CatalogEntry | None) -> list[_Alias]:
    domain = entry.domains[0] if entry and entry.domains else None
    return _initial_aliases(name, domain, entry)


def discovered_tool_matches(
    db: Session,
    organization_id: uuid.UUID,
    *,
    name: str,
    entry: CatalogEntry | None,
    vendor: str | None,
) -> list[MatchCandidate]:
    """Existing tools that a tool created for a discovered application would duplicate."""
    aliases = _discovered_aliases(name, entry)
    return find_matches(
        db,
        organization_id,
        name=name,
        other_names=[a.display for a in aliases if a.kind is AliasKind.NAME],
        domains=[a.value for a in aliases if a.kind is AliasKind.DOMAIN],
        vendor=vendor,
    )


def create_discovered_tool(
    db: Session,
    organization_id: uuid.UUID,
    *,
    name: str,
    entry: CatalogEntry | None,
    vendor: str | None,
    source: DiscoverySource,
    actor_user_id: uuid.UUID | None,
    approval_status: ApprovalStatus = ApprovalStatus.DISCOVERED,
) -> AiTool:
    """Create a tool for an application found by an integration.

    The caller checks ``discovered_tool_matches`` first (automatic creation never
    proceeds past any match), commits, and records the evidence.
    """
    key = _require_name_key(name)
    tool = AiTool(
        organization_id=organization_id,
        name=name,
        normalized_name=key,
        vendor=vendor or (entry.vendor if entry else None),
        category=entry.category.value if entry else AiToolCategory.OTHER.value,
        tool_type=entry.tool_type.value if entry else AiToolType.STANDALONE.value,
        website=entry.website if entry else None,
        catalog_key=entry.key if entry else None,
        approval_status=approval_status.value,
        created_by_user_id=actor_user_id,
    )
    _insert_with_aliases(db, tool, _discovered_aliases(name, entry))
    audit.record(
        db,
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=AuditAction.AI_TOOL_CREATED,
        target_type="ai_tool",
        target_id=tool.id,
        metadata={
            "name": tool.name,
            "approval_status": tool.approval_status,
            "catalog_key": tool.catalog_key,
            "source": source.value,
        },
    )
    return tool


def create_tool(db: Session, ctx: TenantContext, data: AiToolCreate) -> AiTool:
    catalog = get_catalog()
    key = _require_name_key(data.name)
    domain = _website_domain(data.website)
    entry: CatalogEntry | None = None
    if data.catalog_key:
        entry = catalog.get(data.catalog_key)
        if entry is None:
            raise UnprocessableError(code="catalog_entry_not_found")
    else:
        entry = catalog.match(name=data.name, domains=[domain] if domain else [])

    if data.department_id:
        get_department(db, ctx, data.department_id)
    if data.owner_user_id:
        _require_member(db, ctx, data.owner_user_id)

    aliases = _initial_aliases(data.name, domain, entry)
    matches = find_matches(
        db,
        ctx.organization_id,
        name=data.name,
        other_names=[a.display for a in aliases if a.kind is AliasKind.NAME],
        domains=[a.value for a in aliases if a.kind is AliasKind.DOMAIN],
        vendor=data.vendor,
    )
    exact = [m for m in matches if m.exact]
    if exact:
        raise ConflictError(code="duplicate_tool", details=match_details(exact))
    if matches and not data.allow_similar:
        raise ConflictError(code="possible_duplicate", details=match_details(matches))

    now = datetime.now(UTC)
    tool = AiTool(
        organization_id=ctx.organization_id,
        name=data.name,
        normalized_name=key,
        vendor=data.vendor or (entry.vendor if entry else None),
        description=data.description,
        category=data.category.value,
        tool_type=data.tool_type.value,
        website=data.website or (entry.website if entry else None),
        catalog_key=entry.key if entry else None,
        approval_status=data.approval_status.value,
        business_purpose=data.business_purpose,
        notes=data.notes,
        department_id=data.department_id,
        owner_user_id=data.owner_user_id,
        created_by_user_id=ctx.user.id,
        first_observed_at=now,
        last_observed_at=now,
    )
    _insert_with_aliases(db, tool, aliases)
    db.add(
        DiscoveryObservation(
            organization_id=ctx.organization_id,
            ai_tool_id=tool.id,
            source=DiscoverySource.MANUAL.value,
            observation_type=ObservationType.MANUAL_ENTRY.value,
            confidence=Confidence.HIGH.value,
            observed_at=now,
            recorded_by_user_id=ctx.user.id,
            evidence={"catalog_key": entry.key} if entry else {},
        )
    )
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.AI_TOOL_CREATED,
        target_type="ai_tool",
        target_id=tool.id,
        metadata={
            "name": tool.name,
            "approval_status": tool.approval_status,
            "catalog_key": tool.catalog_key,
        },
    )
    _commit(db)
    return tool


# --- Updating --------------------------------------------------------------------

_REQUIRED_FIELDS = {"name", "category", "tool_type", "approval_status"}
_PLAIN_FIELDS = ("vendor", "description", "business_purpose", "notes")


def _replace_tool_alias(
    db: Session, ctx: TenantContext, tool: AiTool, kind: AliasKind, value: str | None, display: str
) -> None:
    """Swap the alias derived from the tool's own name or website."""
    kept = []
    for alias in list_aliases(db, ctx, tool.id):
        if alias.kind == kind.value and alias.source == AliasSource.TOOL.value:
            db.delete(alias)
        elif alias.kind == kind.value:
            kept.append(alias.value)
    db.flush()
    # Skip when cleared, or when this tool already claims the value (e.g. from the catalog).
    if value is None or value in kept:
        return
    db.add(
        AiToolAlias(
            organization_id=ctx.organization_id,
            ai_tool_id=tool.id,
            kind=kind.value,
            value=value,
            display_value=display,
            source=AliasSource.TOOL.value,
        )
    )


def update_tool(db: Session, ctx: TenantContext, tool_id: uuid.UUID, data: AiToolUpdate) -> AiTool:
    tool = get_tool(db, ctx, tool_id)
    _require_active(tool)
    fields = data.model_fields_set
    for name in fields & _REQUIRED_FIELDS:
        if getattr(data, name) is None:
            raise UnprocessableError(code="validation_error", details={"field": name})

    changed: list[str] = []

    if "name" in fields and data.name is not None and data.name != tool.name:
        key = _require_name_key(data.name)
        if key != tool.normalized_name:
            clash = [
                m
                for m in find_matches(
                    db, ctx.organization_id, name=data.name, domains=[], exclude_tool_id=tool.id
                )
                if m.exact
            ]
            if clash:
                raise ConflictError(code="duplicate_tool", details=match_details(clash))
            _replace_tool_alias(db, ctx, tool, AliasKind.NAME, key, data.name)
        tool.name, tool.normalized_name = data.name, key
        changed.append("name")

    if "website" in fields and data.website != tool.website:
        domain = _website_domain(data.website)
        if domain:
            clash = [
                m
                for m in find_matches(
                    db, ctx.organization_id, name="", domains=[domain], exclude_tool_id=tool.id
                )
                if m.exact
            ]
            if clash:
                raise ConflictError(code="duplicate_tool", details=match_details(clash))
        _replace_tool_alias(db, ctx, tool, AliasKind.DOMAIN, domain, domain or "")
        tool.website = data.website
        changed.append("website")

    if "department_id" in fields and data.department_id != tool.department_id:
        if data.department_id:
            get_department(db, ctx, data.department_id)
        tool.department_id = data.department_id
        changed.append("department_id")

    if "owner_user_id" in fields and data.owner_user_id != tool.owner_user_id:
        if data.owner_user_id:
            _require_member(db, ctx, data.owner_user_id)
        tool.owner_user_id = data.owner_user_id
        changed.append("owner_user_id")

    for name in ("category", "tool_type"):
        value = getattr(data, name)
        if name in fields and value is not None and value.value != getattr(tool, name):
            setattr(tool, name, value.value)
            changed.append(name)

    for name in _PLAIN_FIELDS:
        if name in fields and getattr(data, name) != getattr(tool, name):
            setattr(tool, name, getattr(data, name))
            changed.append(name)

    status = data.approval_status
    if "approval_status" in fields and status and status.value != tool.approval_status:
        audit.record(
            db,
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user.id,
            action=AuditAction.AI_TOOL_APPROVAL_CHANGED,
            target_type="ai_tool",
            target_id=tool.id,
            metadata={"from": tool.approval_status, "to": status.value},
        )
        tool.approval_status = status.value

    if changed:
        audit.record(
            db,
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user.id,
            action=AuditAction.AI_TOOL_UPDATED,
            target_type="ai_tool",
            target_id=tool.id,
            metadata={"fields": changed},
        )
    _commit(db)
    return tool


def set_archived(db: Session, ctx: TenantContext, tool_id: uuid.UUID, archived: bool) -> AiTool:
    tool = get_tool(db, ctx, tool_id)
    if (tool.archived_at is not None) == archived:
        return tool
    tool.archived_at = datetime.now(UTC) if archived else None
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.AI_TOOL_ARCHIVED if archived else AuditAction.AI_TOOL_RESTORED,
        target_type="ai_tool",
        target_id=tool.id,
    )
    db.commit()
    return tool


# --- Aliases ---------------------------------------------------------------------


def add_alias(
    db: Session, ctx: TenantContext, tool_id: uuid.UUID, *, kind: AliasKind, value: str
) -> AiToolAlias:
    tool = get_tool(db, ctx, tool_id)
    _require_active(tool)
    if kind is AliasKind.DOMAIN:
        normalized = normalize_domain(value)
        if normalized is None:
            raise UnprocessableError(code="invalid_domain")
        display = normalized
    else:
        normalized = name_key(value)
        if not normalized:
            raise UnprocessableError(code="invalid_alias")
        display = value

    existing = db.scalar(
        select(AiToolAlias).where(
            AiToolAlias.organization_id == ctx.organization_id,
            AiToolAlias.kind == kind.value,
            AiToolAlias.value == normalized,
        )
    )
    if existing is not None:
        if existing.ai_tool_id == tool.id:
            return existing
        other = get_tool(db, ctx, existing.ai_tool_id)
        raise ConflictError(
            code="alias_taken", details={"tool": {"id": str(other.id), "name": other.name}}
        )

    alias = AiToolAlias(
        organization_id=ctx.organization_id,
        ai_tool_id=tool.id,
        kind=kind.value,
        value=normalized,
        display_value=display,
        source=AliasSource.MANUAL.value,
    )
    db.add(alias)
    db.flush()
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.AI_TOOL_ALIAS_ADDED,
        target_type="ai_tool",
        target_id=tool.id,
        metadata={"kind": kind.value, "value": normalized},
    )
    _commit(db, conflict_code="alias_taken")
    return alias


def remove_alias(db: Session, ctx: TenantContext, tool_id: uuid.UUID, alias_id: uuid.UUID) -> None:
    tool = get_tool(db, ctx, tool_id)
    _require_active(tool)
    alias = db.scalar(
        select(AiToolAlias).where(
            AiToolAlias.id == alias_id,
            AiToolAlias.ai_tool_id == tool.id,
            AiToolAlias.organization_id == ctx.organization_id,
        )
    )
    if alias is None:
        raise NotFoundError(code="alias_not_found")
    if alias.source == AliasSource.TOOL.value:
        # Derived from the tool's own name or website; change those instead.
        raise ConflictError(code="alias_protected")
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.AI_TOOL_ALIAS_REMOVED,
        target_type="ai_tool",
        target_id=tool.id,
        metadata={"kind": alias.kind, "value": alias.value},
    )
    db.delete(alias)
    db.commit()
