from enum import StrEnum


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    SECURITY_MANAGER = "security_manager"
    DEPARTMENT_MANAGER = "department_manager"
    EMPLOYEE = "employee"
    AUDITOR = "auditor"


class Locale(StrEnum):
    EN = "en"
    SL = "sl"


def sql_in(values: type[StrEnum]) -> str:
    """Render enum values for a CHECK constraint: ``'a', 'b'``."""
    return ", ".join(f"'{v.value}'" for v in values)
