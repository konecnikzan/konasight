import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Department, Membership
from app.schemas.common import PageParams
from app.security.deps import TenantContext
from app.services import audit
from app.services.audit import AuditAction


def get_department(db: Session, ctx: TenantContext, department_id: uuid.UUID) -> Department:
    department = db.scalar(
        select(Department).where(
            Department.id == department_id, Department.organization_id == ctx.organization_id
        )
    )
    if department is None:
        raise NotFoundError(code="department_not_found")
    return department


def member_count(db: Session, ctx: TenantContext, department_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count(Membership.id)).where(
            Membership.organization_id == ctx.organization_id,
            Membership.department_id == department_id,
        )
    )
    return count or 0


def list_departments(
    db: Session, ctx: TenantContext, page: PageParams
) -> tuple[list[tuple[Department, int]], int]:
    count_col = (
        select(func.count(Membership.id))
        .where(
            Membership.department_id == Department.id,
            Membership.organization_id == ctx.organization_id,
        )
        .correlate(Department)
        .scalar_subquery()
    )
    base = select(Department).where(Department.organization_id == ctx.organization_id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        select(Department, count_col)
        .where(Department.organization_id == ctx.organization_id)
        .order_by(func.lower(Department.name))
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return [(d, int(c)) for d, c in rows], total


def _commit_unique_name(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(code="department_name_taken") from exc


def create_department(db: Session, ctx: TenantContext, *, name: str) -> Department:
    department = Department(organization_id=ctx.organization_id, name=name)
    db.add(department)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(code="department_name_taken") from exc
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.DEPARTMENT_CREATED,
        target_type="department",
        target_id=department.id,
    )
    _commit_unique_name(db)
    return department


def rename_department(
    db: Session, ctx: TenantContext, department_id: uuid.UUID, *, name: str
) -> Department:
    department = get_department(db, ctx, department_id)
    if department.name != name:
        department.name = name
        audit.record(
            db,
            organization_id=ctx.organization_id,
            actor_user_id=ctx.user.id,
            action=AuditAction.DEPARTMENT_RENAMED,
            target_type="department",
            target_id=department.id,
        )
        _commit_unique_name(db)
    return department


def delete_department(db: Session, ctx: TenantContext, department_id: uuid.UUID) -> None:
    department = get_department(db, ctx, department_id)
    db.delete(department)  # memberships.department_id is SET NULL by the FK
    audit.record(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action=AuditAction.DEPARTMENT_DELETED,
        target_type="department",
        target_id=department_id,
    )
    db.commit()
