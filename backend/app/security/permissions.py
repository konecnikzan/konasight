"""Role-based permissions.

Roles are a fixed set (see docs/adr/0003-tenancy-and-rls.md). Authorization is
always enforced here in the backend; the frontend only mirrors it for UX.
"""

from enum import StrEnum

from app.models.enums import MembershipRole


class Permission(StrEnum):
    ORG_READ = "org:read"
    ORG_UPDATE = "org:update"
    MEMBERS_READ = "members:read"
    MEMBERS_INVITE = "members:invite"
    MEMBERS_UPDATE = "members:update"
    MEMBERS_REMOVE = "members:remove"
    DEPARTMENTS_MANAGE = "departments:manage"
    INVENTORY_READ = "inventory:read"
    INVENTORY_MANAGE = "inventory:manage"
    INTEGRATIONS_READ = "integrations:read"
    INTEGRATIONS_MANAGE = "integrations:manage"


_ALL = frozenset(Permission)
_READ_ONLY = frozenset(
    {
        Permission.ORG_READ,
        Permission.MEMBERS_READ,
        Permission.INVENTORY_READ,
        Permission.INTEGRATIONS_READ,
    }
)

ROLE_PERMISSIONS: dict[MembershipRole, frozenset[Permission]] = {
    MembershipRole.OWNER: _ALL,
    MembershipRole.ADMIN: _ALL,
    # Security managers run discovery and maintain the AI inventory, but not the organization.
    MembershipRole.SECURITY_MANAGER: _READ_ONLY
    | {Permission.INVENTORY_MANAGE, Permission.INTEGRATIONS_MANAGE},
    MembershipRole.AUDITOR: _READ_ONLY,
    MembershipRole.DEPARTMENT_MANAGER: frozenset({Permission.ORG_READ, Permission.INVENTORY_READ}),
    MembershipRole.EMPLOYEE: frozenset({Permission.ORG_READ}),
}


def has_permission(role: MembershipRole, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]


def permissions_for(role: MembershipRole) -> list[str]:
    return sorted(p.value for p in ROLE_PERMISSIONS[role])
