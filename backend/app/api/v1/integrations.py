from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.config import get_settings
from app.models import DiscoveryIntegration
from app.models.enums import IntegrationProvider
from app.schemas.integration import (
    ConnectCallback,
    ConnectCallbackRead,
    ConnectStartRead,
    IntegrationRead,
    SyncRunRead,
)
from app.schemas.member import MemberUserRead
from app.security.deps import DbSession, TenantContext, require_permission
from app.security.permissions import Permission
from app.services import integrations
from app.services.integrations import CallbackParams

router = APIRouter(prefix="/integrations", tags=["integrations"])

IntegrationReader = Annotated[
    TenantContext, Depends(require_permission(Permission.INTEGRATIONS_READ))
]
IntegrationManager = Annotated[
    TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE))
]
ENTRA = IntegrationProvider.MICROSOFT_ENTRA
# Shown to administrators before they connect. Must match the app registration.
ENTRA_PERMISSIONS = ["Application.Read.All"]


def _read(db: DbSession, integration: DiscoveryIntegration | None) -> IntegrationRead:
    run = integrations.latest_run(db, integration) if integration else None
    return IntegrationRead(
        provider=ENTRA,
        configured=get_settings().entra_configured,
        status=integration.status if integration else "not_connected",
        tenant_id=integration.external_tenant_id
        if integration and integration.status != "pending"
        else None,
        connected_at=integration.connected_at if integration else None,
        connected_by=MemberUserRead.model_validate(integration.connected_by)
        if integration and integration.connected_by
        else None,
        last_sync_at=integration.last_sync_at if integration else None,
        last_success_at=integration.last_success_at if integration else None,
        last_error_code=integration.last_error_code if integration else None,
        latest_run=SyncRunRead.model_validate(run) if run else None,
        permissions=ENTRA_PERMISSIONS,
    )


@router.get("", response_model=list[IntegrationRead])
def list_integrations(db: DbSession, ctx: IntegrationReader) -> list[IntegrationRead]:
    return [_read(db, integrations.get_integration(db, ctx, ENTRA))]


@router.post("/microsoft-entra/connect", response_model=ConnectStartRead)
def start_connect(db: DbSession, ctx: IntegrationManager) -> ConnectStartRead:
    return ConnectStartRead(url=integrations.start_connect(db, ctx, get_settings()))


@router.post("/microsoft-entra/callback", response_model=ConnectCallbackRead)
def complete_connect(
    body: ConnectCallback, db: DbSession, ctx: IntegrationManager
) -> ConnectCallbackRead:
    result = integrations.complete_connect(
        db, ctx, get_settings(), CallbackParams(**body.model_dump())
    )
    if result.next_url:
        return ConnectCallbackRead(next_url=result.next_url)
    return ConnectCallbackRead(integration=_read(db, result.integration))


@router.post(
    "/microsoft-entra/sync", response_model=SyncRunRead, status_code=status.HTTP_202_ACCEPTED
)
def request_sync(db: DbSession, ctx: IntegrationManager) -> SyncRunRead:
    return SyncRunRead.model_validate(integrations.request_sync(db, ctx, ENTRA))


@router.delete("/microsoft-entra", response_model=IntegrationRead)
def disconnect(db: DbSession, ctx: IntegrationManager) -> IntegrationRead:
    return _read(db, integrations.disconnect(db, ctx, ENTRA))


@router.get("/microsoft-entra/sync-runs", response_model=list[SyncRunRead])
def list_sync_runs(
    db: DbSession,
    ctx: IntegrationReader,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[SyncRunRead]:
    return [SyncRunRead.model_validate(r) for r in integrations.list_runs(db, ctx, ENTRA, limit)]
