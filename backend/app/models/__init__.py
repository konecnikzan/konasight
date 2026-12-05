"""Import every model so Alembic autogenerate and relationships see them."""

from app.models.ai_tool import AiTool, AiToolAlias
from app.models.audit_log import AuditLog
from app.models.base import Base
from app.models.department import Department
from app.models.discovery_observation import DiscoveryObservation
from app.models.integration import DiscoveredApplication, DiscoveryIntegration, IntegrationSyncRun
from app.models.invitation import Invitation
from app.models.membership import Membership
from app.models.organization import Organization
from app.models.user import User

__all__ = [
    "AiTool",
    "AiToolAlias",
    "AuditLog",
    "Base",
    "Department",
    "DiscoveredApplication",
    "DiscoveryIntegration",
    "DiscoveryObservation",
    "IntegrationSyncRun",
    "Invitation",
    "Membership",
    "Organization",
    "User",
]
