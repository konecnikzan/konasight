import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.models.enums import MembershipRole
from app.schemas.common import Page, PageParams, page_params
from app.schemas.department import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.schemas.organization import (
    CurrentOrganizationRead,
    OrganizationCreate,
    OrganizationRead,
    OrganizationUpdate,
)
from app.security.deps import CurrentUser, DbSession, TenantContext, require_permission
from app.security.permissions import Permission, permissions_for
from app.services import departments as department_service
from app.services import organizations as org_service

router = APIRouter(prefix="/organizations", tags=["organizations"])

OrgReader = Annotated[TenantContext, Depends(require_permission(Permission.ORG_READ))]
OrgUpdater = Annotated[TenantContext, Depends(require_permission(Permission.ORG_UPDATE))]
DepartmentManager = Annotated[
    TenantContext, Depends(require_permission(Permission.DEPARTMENTS_MANAGE))
]


def _current(ctx: TenantContext) -> CurrentOrganizationRead:
    return CurrentOrganizationRead(
        **OrganizationRead.model_validate(ctx.organization).model_dump(),
        role=MembershipRole(ctx.membership.role),
        permissions=permissions_for(ctx.role),
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_organization(
    body: OrganizationCreate, db: DbSession, user: CurrentUser
) -> OrganizationRead:
    organization = org_service.create_organization(
        db, user, name=body.name, default_locale=body.default_locale
    )
    return OrganizationRead.model_validate(organization)


@router.get("/current")
def get_current_organization(ctx: OrgReader) -> CurrentOrganizationRead:
    return _current(ctx)


@router.patch("/current")
def update_current_organization(
    body: OrganizationUpdate, db: DbSession, ctx: OrgUpdater
) -> CurrentOrganizationRead:
    org_service.update_organization(db, ctx, name=body.name, default_locale=body.default_locale)
    return _current(ctx)


@router.get("/current/departments")
def list_departments(
    db: DbSession, ctx: OrgReader, page: Annotated[PageParams, Depends(page_params)]
) -> Page[DepartmentRead]:
    rows, total = department_service.list_departments(db, ctx, page)
    return Page(
        items=[
            DepartmentRead(id=d.id, name=d.name, member_count=count, created_at=d.created_at)
            for d, count in rows
        ],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post("/current/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    body: DepartmentCreate, db: DbSession, ctx: DepartmentManager
) -> DepartmentRead:
    d = department_service.create_department(db, ctx, name=body.name)
    return DepartmentRead(id=d.id, name=d.name, member_count=0, created_at=d.created_at)


@router.patch("/current/departments/{department_id}")
def rename_department(
    department_id: uuid.UUID, body: DepartmentUpdate, db: DbSession, ctx: DepartmentManager
) -> DepartmentRead:
    d = department_service.rename_department(db, ctx, department_id, name=body.name)
    count = department_service.member_count(db, ctx, department_id)
    return DepartmentRead(id=d.id, name=d.name, member_count=count, created_at=d.created_at)


@router.delete("/current/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: uuid.UUID, db: DbSession, ctx: DepartmentManager) -> Response:
    department_service.delete_department(db, ctx, department_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
