"""Applying a source's applications to the inventory. Provider-neutral.

For each application in the source:

1. **Classify** it against the organization's inventory and the catalog:
   exact domain/name matches link to an existing tool; a catalog match links to
   (or creates) the catalog tool; similar names and AI keywords go to review.
   Everything else is ignored and not stored.
2. **Record evidence** for linked applications as observations that state exactly
   what they prove (discovered / authorized / assigned), never usage. Evidence is
   fingerprinted, so an unchanged application records nothing on later syncs, and
   a change (e.g. more assigned users) records a new observation.

Nothing is merged and nothing is ever deleted.
"""

import hashlib
import json
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from app.catalog import Catalog, CatalogEntry, get_catalog
from app.core.db import get_session_factory, set_rls_scope
from app.integrations.base import (
    ApplicationSignals,
    DiscoveryClient,
    IntegrationError,
    SourceApplication,
)
from app.models import (
    AiTool,
    AiToolAlias,
    DiscoveredApplication,
    DiscoveryIntegration,
    DiscoveryObservation,
    IntegrationSyncRun,
)
from app.models.enums import (
    AliasKind,
    Confidence,
    DiscoveredAppReason,
    DiscoveredAppStatus,
    DiscoverySource,
    IntegrationStatus,
    ObservationType,
    SyncStatus,
)
from app.services import inventory
from app.services.normalization import name_key, names_similar, parent_domains

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
MAX_SUGGESTIONS = 5
# Whole words (or "gpt" anywhere) that suggest an AI application worth a review.
AI_KEYWORDS = re.compile(
    r"gpt|(?<![a-z0-9])(ai|llm|llms|genai|openai|anthropic|chatbot|copilot)(?![a-z0-9])",
    re.IGNORECASE,
)
_CERTAIN_DOMAIN = {DiscoveredAppReason.TOOL_DOMAIN, DiscoveredAppReason.CATALOG_DOMAIN}


# --- Classification ----------------------------------------------------------------------


@dataclass
class Classification:
    reason: DiscoveredAppReason
    tool_id: uuid.UUID | None = None
    catalog_key: str | None = None
    suggestions: dict[str, list[str]] = field(default_factory=dict)


class InventoryIndex:
    """A snapshot of one organization's tools and aliases, for matching."""

    def __init__(self, db: Session, organization_id: uuid.UUID) -> None:
        self.names: dict[str, set[uuid.UUID]] = {}
        self.domains: dict[str, set[uuid.UUID]] = {}
        self.by_catalog: dict[str, uuid.UUID] = {}
        self.tool_names: list[tuple[uuid.UUID, str]] = []
        for kind, value, tool_id in db.execute(
            select(AiToolAlias.kind, AiToolAlias.value, AiToolAlias.ai_tool_id).where(
                AiToolAlias.organization_id == organization_id
            )
        ):
            target = self.names if kind == AliasKind.NAME.value else self.domains
            target.setdefault(value, set()).add(tool_id)
        for tool_id, normalized, catalog_key in db.execute(
            select(AiTool.id, AiTool.normalized_name, AiTool.catalog_key)
            .where(AiTool.organization_id == organization_id)
            .order_by(AiTool.created_at)
        ):
            self.tool_names.append((tool_id, normalized))
            if catalog_key:
                self.by_catalog.setdefault(catalog_key, tool_id)

    def add(self, tool: AiTool) -> None:
        self.tool_names.append((tool.id, tool.normalized_name))
        self.names.setdefault(tool.normalized_name, set()).add(tool.id)
        if tool.catalog_key:
            self.by_catalog.setdefault(tool.catalog_key, tool.id)

    def tools_for_hosts(self, hosts: tuple[str, ...]) -> set[uuid.UUID]:
        found: set[uuid.UUID] = set()
        for host in hosts:
            for domain in parent_domains(host):
                found |= self.domains.get(domain, set())
        return found


def _catalog_entry(app: SourceApplication, catalog: Catalog) -> tuple[CatalogEntry, bool] | None:
    """(entry, matched_by_domain)."""
    for host in app.domains:
        entry = catalog.match_host(host)
        if entry:
            return entry, True
    entry = catalog.match_name(app.name)
    return (entry, False) if entry else None


def classify(
    app: SourceApplication, index: InventoryIndex, catalog: Catalog
) -> Classification | None:
    """How ``app`` relates to the inventory, or ``None`` if it does not look AI-related."""
    by_domain = index.tools_for_hosts(app.domains)
    if len(by_domain) == 1:
        return Classification(DiscoveredAppReason.TOOL_DOMAIN, tool_id=next(iter(by_domain)))
    by_name = index.names.get(name_key(app.name), set())
    if len(by_name) == 1 and not by_domain:
        return Classification(DiscoveredAppReason.TOOL_NAME, tool_id=next(iter(by_name)))
    if by_domain or by_name:
        ids = sorted(str(t) for t in by_domain | by_name)
        return Classification(
            DiscoveredAppReason.AMBIGUOUS, suggestions={"tool_ids": ids[:MAX_SUGGESTIONS]}
        )

    found = _catalog_entry(app, catalog)
    if found:
        entry, by_host = found
        reason = DiscoveredAppReason.CATALOG_DOMAIN if by_host else DiscoveredAppReason.CATALOG_NAME
        return Classification(
            reason,
            tool_id=index.by_catalog.get(entry.key),
            catalog_key=entry.key,
            suggestions={"catalog_keys": [entry.key]},
        )

    key = name_key(app.name)
    similar_tools = [str(t) for t, n in index.tool_names if key and names_similar(key, n)]
    similar_catalog = [
        e.key for e in catalog.entries if key and names_similar(key, name_key(e.name))
    ]
    if similar_tools or similar_catalog:
        suggestions = {
            "tool_ids": similar_tools[:MAX_SUGGESTIONS],
            "catalog_keys": similar_catalog[:MAX_SUGGESTIONS],
        }
        return Classification(DiscoveredAppReason.SIMILAR_NAME, suggestions=suggestions)
    if AI_KEYWORDS.search(app.name):
        return Classification(DiscoveredAppReason.AI_KEYWORD)
    return None


# --- Evidence ----------------------------------------------------------------------------


def signals_dict(signals: ApplicationSignals, app: SourceApplication) -> dict[str, Any]:
    return {
        "enabled": app.enabled,
        "assignment_required": app.assignment_required,
        "assigned_users": signals.assigned_users,
        "assigned_groups": signals.assigned_groups,
        "assignments_truncated": signals.assignments_truncated,
        "application_permissions": list(signals.application_permissions),
    }


def evidence_for(app: DiscoveredApplication) -> list[tuple[ObservationType, dict[str, Any]]]:
    """Observations an application's current state supports. Never usage."""
    base = {"application": app.name, "app_id": app.app_id, "publisher": app.publisher}
    signals = app.signals or {}
    items: list[tuple[ObservationType, dict[str, Any]]] = [
        (ObservationType.APPLICATION_DISCOVERED, {**base, "enabled": signals.get("enabled", True)})
    ]
    permissions = signals.get("application_permissions") or []
    if permissions:
        items.append(
            (
                ObservationType.APPLICATION_AUTHORIZED,
                {**base, "application_permissions": sorted(permissions)},
            )
        )
    users = int(signals.get("assigned_users") or 0)
    groups = int(signals.get("assigned_groups") or 0)
    if users or groups:
        items.append(
            (
                ObservationType.APPLICATION_ASSIGNED,
                {
                    **base,
                    "assigned_users": users,
                    "assigned_groups": groups,
                    "assignments_truncated": bool(signals.get("assignments_truncated")),
                    "assignment_required": signals.get("assignment_required"),
                },
            )
        )
    return items


def _fingerprint(
    organization_id: uuid.UUID,
    source: DiscoverySource,
    external_id: str,
    observation_type: ObservationType,
    evidence: dict[str, Any],
) -> str:
    payload = json.dumps(
        [str(organization_id), source.value, external_id, observation_type.value, evidence],
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _confidence(app: DiscoveredApplication) -> Confidence:
    if app.status == DiscoveredAppStatus.LINKED.value:
        return Confidence.HIGH  # confirmed by an administrator
    if DiscoveredAppReason(app.reason) in _CERTAIN_DOMAIN:
        return Confidence.HIGH
    return Confidence.MEDIUM


def record_evidence(
    db: Session,
    app: DiscoveredApplication,
    *,
    source: DiscoverySource,
    observed_at: datetime,
    recorded_by_user_id: uuid.UUID | None = None,
) -> int:
    """Insert observations for a linked application; returns how many were new."""
    if app.ai_tool_id is None:
        return 0
    confidence = _confidence(app)
    rows = [
        {
            "id": uuid.uuid7(),
            "organization_id": app.organization_id,
            "ai_tool_id": app.ai_tool_id,
            "source": source.value,
            "observation_type": observation_type.value,
            "external_id": app.external_id,
            "recorded_by_user_id": recorded_by_user_id,
            "observed_at": observed_at,
            "confidence": confidence.value,
            "evidence": evidence,
            "fingerprint": _fingerprint(
                app.organization_id, source, app.external_id, observation_type, evidence
            ),
        }
        for observation_type, evidence in evidence_for(app)
    ]
    result = db.execute(
        pg_insert(DiscoveryObservation)
        .values(rows)
        .on_conflict_do_nothing(
            index_elements=["organization_id", "fingerprint"],
            index_where=DiscoveryObservation.fingerprint.is_not(None),
        )
        .returning(DiscoveryObservation.id)
    )
    inserted = len(result.all())
    tool = db.get(AiTool, app.ai_tool_id)
    if tool is not None:
        tool.last_observed_at = max(tool.last_observed_at or observed_at, observed_at)
        tool.first_observed_at = min(tool.first_observed_at or observed_at, observed_at)
    return inserted


# --- Applying a sync ---------------------------------------------------------------------


@dataclass
class _Plan:
    app: SourceApplication
    row: DiscoveredApplication | None
    classification: Classification | None
    fetch_signals: bool


def _plan(
    apps: list[SourceApplication],
    existing: dict[str, DiscoveredApplication],
    index: InventoryIndex,
    catalog: Catalog,
) -> list[_Plan]:
    plans: list[_Plan] = []
    for app in apps:
        row = existing.get(app.external_id)
        if row is not None and row.status == DiscoveredAppStatus.IGNORED.value:
            plans.append(_Plan(app, row, None, fetch_signals=False))
        elif row is not None and row.status != DiscoveredAppStatus.PENDING_REVIEW.value:
            plans.append(_Plan(app, row, None, fetch_signals=True))
        else:
            classification = classify(app, index, catalog)
            if classification is not None or row is not None:
                plans.append(_Plan(app, row, classification, fetch_signals=True))
    return plans


def _resolve_tool(
    db: Session,
    integration: DiscoveryIntegration,
    classification: Classification,
    index: InventoryIndex,
    catalog: Catalog,
    stats: dict[str, int],
) -> uuid.UUID | None:
    if classification.tool_id is not None or classification.catalog_key is None:
        return classification.tool_id
    if classification.catalog_key in index.by_catalog:
        return index.by_catalog[classification.catalog_key]
    entry = catalog.get(classification.catalog_key)
    if entry is None:
        return None
    if inventory.discovered_tool_matches(
        db, integration.organization_id, name=entry.name, entry=entry, vendor=entry.vendor
    ):
        return None  # something similar exists: a person decides
    tool = inventory.create_discovered_tool(
        db,
        integration.organization_id,
        name=entry.name,
        entry=entry,
        vendor=entry.vendor,
        source=DiscoverySource(integration.provider),
        actor_user_id=None,
    )
    db.flush()
    index.add(tool)
    stats["tools_created"] += 1
    return tool.id


def apply_applications(
    db: Session,
    integration: DiscoveryIntegration,
    client: DiscoveryClient,
    apps: list[SourceApplication],
    now: datetime,
) -> dict[str, int]:
    """Classify, fetch signals for AI-related applications, and record evidence. Commits."""
    organization_id = integration.organization_id
    source = DiscoverySource(integration.provider)
    catalog = get_catalog()
    existing = {
        row.external_id: row
        for row in db.scalars(
            select(DiscoveredApplication).where(
                DiscoveredApplication.organization_id == organization_id,
                DiscoveredApplication.integration_id == integration.id,
            )
        )
    }
    plans = _plan(apps, existing, InventoryIndex(db, organization_id), catalog)
    db.commit()  # end the read transaction before calling the provider

    signals = {
        p.app.external_id: signals_dict(client.get_signals(p.app), p.app)
        for p in plans
        if p.fetch_signals
    }

    stats = {
        "applications_scanned": len(apps),
        "ai_applications": 0,
        "tools_created": 0,
        "observations_recorded": 0,
        "pending_review": 0,
    }
    index = InventoryIndex(db, organization_id)
    for plan in plans:
        app, row, classification = plan.app, plan.row, plan.classification
        if row is None:
            if classification is None:  # not planned without one; defensive
                continue
            row = DiscoveredApplication(
                organization_id=organization_id,
                integration_id=integration.id,
                external_id=app.external_id,
                reason=classification.reason.value,
                status=DiscoveredAppStatus.PENDING_REVIEW.value,
                first_seen_at=now,
                suggestions={},
                signals={},
            )
            db.add(row)
        row.name = app.name
        row.app_id = app.app_id
        row.publisher = app.publisher
        row.domains = list(app.domains)
        row.last_seen_at = now
        row.removed_at = None
        if app.external_id in signals:
            row.signals = signals[app.external_id]
        if row.status == DiscoveredAppStatus.IGNORED.value:
            continue
        stats["ai_applications"] += 1

        if classification is not None and row.status == DiscoveredAppStatus.PENDING_REVIEW.value:
            row.reason = classification.reason.value
            row.suggestions = classification.suggestions
            tool_id = _resolve_tool(db, integration, classification, index, catalog, stats)
            if tool_id is not None:
                row.status = DiscoveredAppStatus.MATCHED.value
                row.ai_tool_id = tool_id
        if row.status == DiscoveredAppStatus.PENDING_REVIEW.value:
            stats["pending_review"] += 1
            continue
        db.flush()
        stats["observations_recorded"] += record_evidence(db, row, source=source, observed_at=now)

    seen = {app.external_id for app in apps}
    for external_id, row in existing.items():
        if external_id not in seen and row.removed_at is None:
            row.removed_at = now
    db.commit()
    return stats


# --- Running a sync job ------------------------------------------------------------------


@dataclass(frozen=True)
class SyncOutcome:
    retry_in: float | None = None


ClientFactory = Callable[[str], DiscoveryClient]


def _finish_failed(
    db: Session, run: IntegrationSyncRun, integration: DiscoveryIntegration, code: str
) -> None:
    db.refresh(integration)  # it may have been disconnected meanwhile
    run.status = SyncStatus.FAILED.value
    run.error_code = code
    run.finished_at = datetime.now(UTC)
    if integration.status in (IntegrationStatus.CONNECTED.value, IntegrationStatus.ERROR.value):
        integration.status = IntegrationStatus.ERROR.value
        integration.last_error_code = code
    db.commit()


def run_sync(
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
    *,
    make_client: ClientFactory,
    session_factory: sessionmaker[Session] | None = None,
) -> SyncOutcome:
    """Execute one queued sync run. Safe to call more than once for the same run."""
    db = (session_factory or get_session_factory())()
    try:
        set_rls_scope(db, organization_id=organization_id)
        run = db.scalar(
            select(IntegrationSyncRun)
            .where(
                IntegrationSyncRun.id == run_id,
                IntegrationSyncRun.organization_id == organization_id,
            )
            .with_for_update(skip_locked=True, of=IntegrationSyncRun)
        )
        if run is None or run.status != SyncStatus.QUEUED.value:
            db.rollback()
            return SyncOutcome()  # duplicate delivery, or already handled
        integration = db.get(DiscoveryIntegration, run.integration_id)
        if integration is None:  # cannot happen: FK with cascade
            db.rollback()
            return SyncOutcome()
        tenant_id = integration.external_tenant_id
        if (
            integration.status
            not in (IntegrationStatus.CONNECTED.value, IntegrationStatus.ERROR.value)
            or not tenant_id
        ):
            _finish_failed(db, run, integration, "integration_disconnected")
            return SyncOutcome()

        now = datetime.now(UTC)
        run.status = SyncStatus.RUNNING.value
        run.started_at = run.started_at or now
        run.attempts += 1
        integration.last_sync_at = now
        db.commit()

        try:
            client = make_client(tenant_id)
            apps = client.list_applications()
            stats = apply_applications(db, integration, client, apps, now)
        except IntegrationError as exc:
            db.rollback()
            if exc.retryable and run.attempts < MAX_ATTEMPTS:
                run.status = SyncStatus.QUEUED.value
                run.error_code = exc.code
                db.commit()
                return SyncOutcome(retry_in=exc.retry_after or 60.0 * run.attempts)
            _finish_failed(db, run, integration, exc.code)
            return SyncOutcome()
        except Exception:
            db.rollback()
            logger.exception("sync_failed", extra={"run_id": str(run_id)})
            _finish_failed(db, run, integration, "internal_error")
            return SyncOutcome()

        db.refresh(integration)  # it may have been disconnected meanwhile
        run.status = SyncStatus.SUCCEEDED.value
        run.stats = stats
        run.error_code = None
        run.finished_at = datetime.now(UTC)
        integration.last_success_at = run.finished_at
        if integration.status == IntegrationStatus.ERROR.value:
            integration.status = IntegrationStatus.CONNECTED.value
            integration.last_error_code = None
        db.commit()
        return SyncOutcome()
    finally:
        db.close()
