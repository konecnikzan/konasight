"""Request-level authentication and tenant resolution (FastAPI dependencies).

The ``X-Organization-Id`` header is only a *selector*. Access is granted solely
through the caller's membership in that organization; a non-member receives the
same 404 as for a non-existent organization, so organization ids cannot be
probed. ``TenantContext`` is the only source of ``organization_id`` for services.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db, set_rls_scope
from app.core.errors import AppError, ForbiddenError, NotFoundError, UnauthorizedError
from app.models import Membership, Organization, User
from app.models.enums import MembershipRole
from app.security.jwt import AuthClaims, JwksCache, TokenVerifier, http_jwks_fetcher
from app.security.permissions import Permission, has_permission
from app.services import users as user_service

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    settings = get_settings()
    cache = JwksCache(
        http_jwks_fetcher(settings.auth_jwks_url),
        min_refresh_interval=settings.auth_jwks_min_refresh_interval,
    )
    return TokenVerifier(settings, cache)


def get_auth_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> AuthClaims:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError()
    return verifier.verify(credentials.credentials)


def get_current_user(
    claims: Annotated[AuthClaims, Depends(get_auth_claims)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user = user_service.get_or_provision(db, claims)
    set_rls_scope(db, user_id=user.id)
    return user


@dataclass(frozen=True, slots=True)
class TenantContext:
    user: User
    organization: Organization
    membership: Membership

    @property
    def organization_id(self) -> uuid.UUID:
        return self.organization.id

    @property
    def role(self) -> MembershipRole:
        return MembershipRole(self.membership.role)


def get_tenant_context(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    x_organization_id: Annotated[str | None, Header()] = None,
) -> TenantContext:
    if not x_organization_id:
        raise AppError("An organization must be selected.", code="organization_required")
    try:
        org_id = uuid.UUID(x_organization_id)
    except ValueError as exc:
        raise NotFoundError(code="organization_not_found") from exc

    row = db.execute(
        select(Membership, Organization)
        .join(Organization, Organization.id == Membership.organization_id)
        .where(Membership.organization_id == org_id, Membership.user_id == user.id)
    ).one_or_none()
    if row is None:
        raise NotFoundError(code="organization_not_found")

    membership, organization = row
    set_rls_scope(db, organization_id=organization.id, user_id=user.id)
    return TenantContext(user=user, organization=organization, membership=membership)


def require_permission(permission: Permission) -> Callable[..., TenantContext]:
    def dependency(
        ctx: Annotated[TenantContext, Depends(get_tenant_context)],
    ) -> TenantContext:
        if not has_permission(ctx.role, permission):
            raise ForbiddenError()
        return ctx

    return dependency


CurrentUser = Annotated[User, Depends(get_current_user)]
Claims = Annotated[AuthClaims, Depends(get_auth_claims)]
DbSession = Annotated[Session, Depends(get_db)]
