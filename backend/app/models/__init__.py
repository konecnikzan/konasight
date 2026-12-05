"""Import every model so Alembic autogenerate and relationships see them."""

from app.models.audit_log import AuditLog
from app.models.base import Base
from app.models.department import Department
from app.models.invitation import Invitation
from app.models.membership import Membership
from app.models.organization import Organization
from app.models.user import User

__all__ = [
    "AuditLog",
    "Base",
    "Department",
    "Invitation",
    "Membership",
    "Organization",
    "User",
]
