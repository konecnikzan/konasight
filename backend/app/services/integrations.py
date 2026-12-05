"""Connecting, disconnecting and synchronizing discovery integrations.

Microsoft Entra connect flow (see ``integrations/microsoft_entra/oauth.py``):

1. ``start_connect``: a manager starts; we store a hash of a random ``state`` and
   return the Microsoft sign-in URL. PKCE verifier and nonce are derived from the
   state with HMAC, so no secret is stored.
2. ``complete_connect`` (sign-in step): the callback's code yields the verified
   tenant; we return the admin consent URL for exactly that tenant.
3. ``complete_connect`` (consent step): the callback must name the same tenant and
   an app-only Graph call must succeed. The connection is then active and the first
   sync is queued.

Every step is bound to the organization and the user who started it.
"""

import base64
import hashlib
import hmac
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.integrations.base import DiscoveryClient, IntegrationError
from app.integrations.microsoft_entra import EntraDiscoveryClient
from app.integrations.microsoft_entra import oauth as entra_oauth
from app.integrations.microsoft_entra.graph import GraphClient
from app.models import DiscoveryIntegration, IntegrationSyncRun
from app.models.enums import (
    ConnectStep,
    IntegrationProvider,
    IntegrationStatus,
    SyncStatus,
    SyncTrigger,
)
from app.security.deps import TenantContext
from app.services import audit
from app.services.audit import AuditAction
from app.workers import dispatch

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = (IntegrationStatus.CONNECTED.value, IntegrationStatus.ERROR.value)
IN_PROGRESS = (SyncStatus.QUEUED.value, SyncStatus.RUNNING.value)
# A queued/running run older than this is considered abandoned (worker lost).
STALE_RUN_AFTER = timedelta(hours=1)


def make_client(tenant_id: str) -> DiscoveryClient:
    """The discovery client for a connected tenant. Replaced in tests."""
    return EntraDiscoveryClient(GraphClient(get_settings(), tenant_id))


# --- State helpers ------------------------------------------------------------------


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _derive(settings: Settings, purpose: str, state: str) -> str:
    if settings.app_secret_key is None:
        raise ServiceUnavailableError(code="integration_not_configured")
    key = settings.app_secret_key.get_secret_value().encode()
    return _b64(hmac.new(key, f"{purpose}:{state}".encode(), hashlib.sha256).digest())


def _hash_state(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


def _pkce_challenge(verifier: str) -> str:
    return _b64(hashlib.sha256(verifier.encode()).digest())


# --- Reading ----------------------------------------------------------------------------


def get_integration(
    db: Session, ctx: TenantContext, provider: IntegrationProvider
) -> DiscoveryIntegration | None:
    return db.scalar(
        select(DiscoveryIntegration).where(
            DiscoveryIntegration.organization_id == ctx.organization_id,
            DiscoveryIntegration.provider == provider.value,
        )
    )


def latest_run(db: Session, integration: DiscoveryIntegration) -> IntegrationSyncRun | None:
    return db.scalar(
        select(IntegrationSyncRun)
        .where(
            IntegrationSyncRun.organization_id == integration.organization_id,
            IntegrationSyncRun.integration_id == integration.id,
        )
        .order_by(IntegrationSyncRun.created_at.desc())
        .limit(1)
    )


def list_runs(
    db: Session, ctx: TenantContext, provider: IntegrationProvider, limit: int
) -> list[IntegrationSyncRun]:
    integration = get_integration(db, ctx, provider)
    if integration is None:
        return []
    return list(
        db.scalars(
            select(IntegrationSyncRun)
            .where(
                IntegrationSyncRun.organization_id == ctx.organization_id,
                IntegrationSyncRun.integration_id == integration.id,
            )
            .order_by(IntegrationSyncRun.created_at.desc())
            .limit(limit)
        )
    )


# --- Connecting -------------------------------------------------------------------------


def _require_configured(settings: Settings) -> None:
    if not settings.entra_configured:
        raise ServiceUnavailableError(code="integration_not_configured")


def start_connect(db: Session, ctx: TenantContext, settings: Settings) -> str:
    _require_configured(settings)
    integration = get_integration(db, ctx, IntegrationProvider.MICROSOFT_ENTRA)
    if integration and integration.status in ACTIVE_STATUSES:
        raise ConflictError(code="integration_already_connected")
    if integration is None:
        integration = DiscoveryIntegration(
            organization_id=ctx.organization_id,
            provider=IntegrationProvider.MICROSOFT_ENTRA.value,
            status=IntegrationStatus.PENDING.value,
        )
        db.add(integration)
    state = secrets.token_urlsafe(32)
    integration.status = IntegrationStatus.PENDING.value
    integration.external_tenant_id = None
    _set_pending(integration, ctx, settings, ConnectStep.SIGN_IN, state)
    db.commit()
    verifier = _derive(settings, "pkce", state)
    return entra_oauth.sign_in_url(
        settings,
        state=state,
        nonce=_derive(settings, "nonce", state),
        code_challenge=_pkce_challenge(verifier),
    )


def _set_pending(
    integration: DiscoveryIntegration,
    ctx: TenantContext,
    settings: Settings,
    step: ConnectStep,
    state: str,
) -> None:
    integration.pending_step = step.value
    integration.pending_state_hash = _hash_state(state)
    integration.pending_user_id = ctx.user.id
    integration.pending_expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.integration_connect_ttl_minutes
    )


def _clear_pending(integration: DiscoveryIntegration) -> None:
    integration.pending_step = None
    integration.pending_state_hash = None
    integration.pending_user_id = None
    integration.pending_expires_at = None


@dataclass(frozen=True)
class CallbackParams:
    state: str
    code: str | None = None
    tenant: str | None = None
    admin_consent: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class ConnectResult:
    """Either the next URL to visit, or the finished connection."""

    next_url: str | None = None
    integration: DiscoveryIntegration | None = None


def complete_connect(
    db: Session, ctx: TenantContext, settings: Settings, params: CallbackParams
) -> ConnectResult:
    _require_configured(settings)
    integration = get_integration(db, ctx, IntegrationProvider.MICROSOFT_ENTRA)
    if (
        integration is None
        or integration.status != IntegrationStatus.PENDING.value
        or integration.pending_state_hash is None
        or integration.pending_expires_at is None
        or not hmac.compare_digest(integration.pending_state_hash, _hash_state(params.state))
        or integration.pending_user_id != ctx.user.id
    ):
        raise BadRequestError(code="invalid_connect_state")
    if integration.pending_expires_at < datetime.now(UTC):
        raise BadRequestError(code="connect_expired")

    if params.error:
        _abandon(db, integration)
        raise BadRequestError(code="connect_declined")
    if integration.pending_step == ConnectStep.SIGN_IN.value:
        return _complete_sign_in(db, ctx, settings, integration, params)
    return _complete_consent(db, ctx, settings, integration, params)


def _abandon(db: Session, integration: DiscoveryIntegration) -> None:
    _clear_pending(integration)
    integration.status = IntegrationStatus.DISCONNECTED.value
    integration.external_tenant_id = None
    db.commit()


def _complete_sign_in(
    db: Session,
    ctx: TenantContext,
    settings: Settings,
    integration: DiscoveryIntegration,
    params: CallbackParams,
) -> ConnectResult:
    if not params.code:
        raise BadRequestError(code="invalid_connect_state")
    try:
        admin = entra_oauth.verify_administrator(
            settings,
            code=params.code,
            code_verifier=_derive(settings, "pkce", params.state),
            nonce=_derive(settings, "nonce", params.state),
        )
    except IntegrationError as exc:
        _abandon(db, integration)
        raise BadRequestError(code=exc.code) from exc
    if tenant_in_use(db, ctx, admin.tenant_id):
        _abandon(db, integration)
        raise ConflictError(code="tenant_already_connected")

    state = secrets.token_urlsafe(32)
    integration.external_tenant_id = admin.tenant_id
    _set_pending(integration, ctx, settings, ConnectStep.CONSENT, state)
    db.commit()
    return ConnectResult(
        next_url=entra_oauth.admin_consent_url(settings, tenant_id=admin.tenant_id, state=state)
    )


def tenant_in_use(db: Session, ctx: TenantContext, tenant_id: str) -> bool:
    return bool(
        db.scalar(
            text("SELECT konasight_tenant_in_use(:provider, :tenant, :org)"),
            {
                "provider": IntegrationProvider.MICROSOFT_ENTRA.value,
                "tenant": tenant_id,
                "org": ctx.organization_id,
            },
        )
    )


def _complete_consent(
    db: Session,
    ctx: TenantContext,
    settings: Settings,
    integration: DiscoveryIntegration,
    params: CallbackParams,
) -> ConnectResult:
    tenant_id = integration.external_tenant_id
    # The consent redirect is unsigned: accept it only for the verified tenant.
    if (
        not tenant_id
        or (params.admin_consent or "").lower() != "true"
        or (params.tenant or "").lower() != tenant_id.lower()
    ):
        _abandon(db, integration)
        raise BadRequestError(code="consent_mismatch")
    try:
        make_client(tenant_id).validate_connection()
    except IntegrationError as exc:
        # Consent can take a moment to apply. Keep the pending state so the
        # administrator can retry until it expires.
        db.rollback()
        code = (
            "consent_not_effective"
            if exc.code in ("authorization_failed", "permission_missing")
            else exc.code
        )
        raise ConflictError(code=code) from exc

    now = datetime.now(UTC)
    _clear_pending(integration)
    integration.status = IntegrationStatus.CONNECTED.value
    integration.connected_by_user_id = ctx.user.id
    integration.connected_at = now
    integration.disconnected_at = None
    integration.last_error_code = None
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.INTEGRATION_CONNECTED,
        target_type="discovery_integration",
        target_id=integration.id,
        metadata={"provider": integration.provider, "tenant_id": tenant_id},
    )
    run = _new_run(integration, SyncTrigger.INITIAL, ctx.user.id)
    db.add(run)
    try:
        db.commit()
    except IntegrityError as exc:  # another organization connected the tenant meanwhile
        db.rollback()
        raise ConflictError(code="tenant_already_connected") from exc
    _enqueue(db, run)
    db.refresh(integration)
    return ConnectResult(integration=integration)


# --- Disconnecting ----------------------------------------------------------------------


def disconnect(
    db: Session, ctx: TenantContext, provider: IntegrationProvider
) -> DiscoveryIntegration:
    integration = get_integration(db, ctx, provider)
    if integration is None or integration.status not in ACTIVE_STATUSES:
        raise NotFoundError(code="integration_not_connected")
    integration.status = IntegrationStatus.DISCONNECTED.value
    integration.disconnected_at = datetime.now(UTC)
    _clear_pending(integration)
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.INTEGRATION_DISCONNECTED,
        target_type="discovery_integration",
        target_id=integration.id,
        metadata={"provider": integration.provider, "tenant_id": integration.external_tenant_id},
    )
    db.commit()
    return integration


# --- Synchronizing ----------------------------------------------------------------------


def _new_run(
    integration: DiscoveryIntegration, trigger: SyncTrigger, user_id: uuid.UUID | None
) -> IntegrationSyncRun:
    return IntegrationSyncRun(
        organization_id=integration.organization_id,
        integration_id=integration.id,
        trigger=trigger.value,
        status=SyncStatus.QUEUED.value,
        requested_by_user_id=user_id,
        stats={},
        attempts=0,
    )


def _run_in_progress(db: Session, integration: DiscoveryIntegration) -> bool:
    run = latest_run(db, integration)
    return (
        run is not None
        and run.status in IN_PROGRESS
        and run.created_at > datetime.now(UTC) - STALE_RUN_AFTER
    )


def request_sync(
    db: Session, ctx: TenantContext, provider: IntegrationProvider
) -> IntegrationSyncRun:
    integration = get_integration(db, ctx, provider)
    if integration is None or integration.status not in ACTIVE_STATUSES:
        raise NotFoundError(code="integration_not_connected")
    if _run_in_progress(db, integration):
        raise ConflictError(code="sync_in_progress")
    run = _new_run(integration, SyncTrigger.MANUAL, ctx.user.id)
    db.add(run)
    db.commit()
    _enqueue(db, run)
    return run


def _enqueue(db: Session, run: IntegrationSyncRun) -> None:
    """Hand the run to the worker. Called after commit, so the worker can see it."""
    try:
        dispatch.enqueue_sync(run.organization_id, run.id)
    except Exception as exc:  # the broker is down: make the failure visible
        logger.exception("sync_enqueue_failed", extra={"run_id": str(run.id)})
        run.status = SyncStatus.FAILED.value
        run.error_code = "queue_unavailable"
        run.finished_at = datetime.now(UTC)
        db.commit()
        raise ServiceUnavailableError(code="queue_unavailable") from exc


def schedule_due_syncs(db: Session, settings: Settings) -> int:
    """Queue scheduled runs for every integration not synced within the interval.

    Runs as the worker (no tenant scope): the SECURITY DEFINER function returns
    identifiers only; each run is then created under its own tenant scope.
    """
    from app.core.db import set_rls_scope

    interval = timedelta(hours=settings.integration_sync_interval_hours)
    due = db.execute(
        text("SELECT organization_id, integration_id FROM konasight_due_integrations(:interval)"),
        {"interval": interval},
    ).all()
    db.rollback()
    queued = 0
    for organization_id, integration_id in due:
        set_rls_scope(db, organization_id=organization_id)
        integration = db.get(DiscoveryIntegration, integration_id)
        if integration is None or integration.status not in ACTIVE_STATUSES:
            db.rollback()
            continue
        run = _new_run(integration, SyncTrigger.SCHEDULED, None)
        db.add(run)
        db.commit()
        try:
            _enqueue(db, run)
            queued += 1
        except ServiceUnavailableError:
            break
    set_rls_scope(db, organization_id=None)
    return queued
