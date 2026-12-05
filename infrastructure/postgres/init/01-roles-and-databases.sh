#!/usr/bin/env bash
# Runs once, when the Postgres data directory is first initialised.
#
# Role model (see docs/adr/0003-tenancy-and-rls.md):
#   konasight_migrator  owns the `public` schema objects; used only by Alembic.
#   konasight_app       runtime role for FastAPI; not an owner, no BYPASSRLS,
#                       so row-level security policies always apply to it.
#   konasight_auth      runtime role for Better Auth; owns only the `auth` schema.
#
# Two databases are created: the development database and a test database
# with the identical role layout.
set -euo pipefail

: "${KONASIGHT_MIGRATOR_PASSWORD:?must be set}"
: "${KONASIGHT_APP_PASSWORD:?must be set}"
: "${KONASIGHT_AUTH_PASSWORD:?must be set}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v migrator_pw="$KONASIGHT_MIGRATOR_PASSWORD" \
  -v app_pw="$KONASIGHT_APP_PASSWORD" \
  -v auth_pw="$KONASIGHT_AUTH_PASSWORD" <<'SQL'
CREATE ROLE konasight_migrator LOGIN PASSWORD :'migrator_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE konasight_app      LOGIN PASSWORD :'app_pw'      NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE konasight_auth     LOGIN PASSWORD :'auth_pw'     NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
SQL

for db in konasight konasight_test; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    -c "CREATE DATABASE ${db} OWNER konasight_migrator"

  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" <<SQL
REVOKE ALL ON DATABASE ${db} FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE ${db} TO konasight_migrator, konasight_app, konasight_auth;

-- public schema: owned by the migrator (database owner), usable by the app role.
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO konasight_app;

-- auth schema: Better Auth's identity tables. The FastAPI role has no access.
CREATE SCHEMA auth AUTHORIZATION konasight_auth;
REVOKE ALL ON SCHEMA auth FROM PUBLIC;
SQL
done
