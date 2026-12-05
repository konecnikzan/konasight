"""Helpers for grants and row-level security, used by migrations.

Policies compare rows to transaction-local settings applied by
``app.core.db`` on every transaction:

* ``app.current_org_id``  — the tenant the request is scoped to
* ``app.current_user_id`` — the authenticated application user
"""

from alembic import op

APP_ROLE = "konasight_app"
CURRENT_ORG = "nullif(current_setting('app.current_org_id', true), '')::uuid"
CURRENT_USER = "nullif(current_setting('app.current_user_id', true), '')::uuid"


def grant_app(table: str, privileges: str = "SELECT, INSERT, UPDATE, DELETE") -> None:
    op.execute(f"GRANT {privileges} ON TABLE {table} TO {APP_ROLE}")


def enable_tenant_rls(table: str, *, also_visible: str | None = None) -> None:
    """Restrict ``table`` to rows of the current organization.

    ``also_visible`` adds a SELECT-only policy that widens read visibility (e.g. a
    user's own memberships in other organizations). Writes are always limited to
    the current organization.
    """
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} TO {APP_ROLE} "
        f"USING (organization_id = {CURRENT_ORG}) "
        f"WITH CHECK (organization_id = {CURRENT_ORG})"
    )
    if also_visible:
        op.execute(
            f"CREATE POLICY tenant_also_visible ON {table} FOR SELECT TO {APP_ROLE} "
            f"USING ({also_visible})"
        )


def disable_tenant_rls(table: str) -> None:
    op.execute(f"DROP POLICY IF EXISTS tenant_also_visible ON {table}")
    op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
    op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
