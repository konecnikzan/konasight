import pytest

from app.models.enums import MembershipRole
from app.security.permissions import ROLE_PERMISSIONS, Permission, has_permission

EXPECTED: dict[MembershipRole, set[Permission]] = {
    MembershipRole.OWNER: set(Permission),
    MembershipRole.ADMIN: set(Permission),
    MembershipRole.SECURITY_MANAGER: {
        Permission.ORG_READ,
        Permission.MEMBERS_READ,
        Permission.INVENTORY_READ,
        Permission.INVENTORY_MANAGE,
        Permission.INTEGRATIONS_READ,
        Permission.INTEGRATIONS_MANAGE,
    },
    MembershipRole.AUDITOR: {
        Permission.ORG_READ,
        Permission.MEMBERS_READ,
        Permission.INVENTORY_READ,
        Permission.INTEGRATIONS_READ,
    },
    MembershipRole.DEPARTMENT_MANAGER: {Permission.ORG_READ, Permission.INVENTORY_READ},
    MembershipRole.EMPLOYEE: {Permission.ORG_READ},
}


def test_every_role_has_an_explicit_permission_set() -> None:
    assert set(ROLE_PERMISSIONS) == set(MembershipRole)


@pytest.mark.parametrize("role", list(MembershipRole))
def test_role_permissions_match_specification(role: MembershipRole) -> None:
    assert set(ROLE_PERMISSIONS[role]) == EXPECTED[role]
    for permission in Permission:
        assert has_permission(role, permission) is (permission in EXPECTED[role])
