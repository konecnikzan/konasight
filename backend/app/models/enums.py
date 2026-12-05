from enum import StrEnum


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    SECURITY_MANAGER = "security_manager"
    DEPARTMENT_MANAGER = "department_manager"
    EMPLOYEE = "employee"
    AUDITOR = "auditor"


class Locale(StrEnum):
    """Supported interface languages. Adding one: a value here, a frontend message
    catalog, and an email template per language (see README, "Adding a language")."""

    EN = "en"


DEFAULT_LOCALE = Locale.EN

# Format-only check in the database, so adding a language needs no migration;
# the API validates against ``Locale``.
LOCALE_FORMAT_SQL = "'^[a-z]{2,3}(-[A-Z]{2})?$'"


def locale_path(locale: Locale, path: str) -> str:
    """URL path for ``locale``. The default locale has no prefix (``/invite/x``)."""
    return path if locale is DEFAULT_LOCALE else f"/{locale.value}{path}"


def sql_in(values: type[StrEnum]) -> str:
    """Render enum values for a CHECK constraint: ``'a', 'b'``."""
    return ", ".join(f"'{v.value}'" for v in values)
