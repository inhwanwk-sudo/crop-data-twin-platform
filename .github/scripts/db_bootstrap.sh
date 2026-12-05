#!/usr/bin/env bash
# Prepares the THROWAWAY PostGIS service container of a CI run so that the project's temporary-schema test method
# (PD-21: schema test_<random> built from the DDL files, dropped at the end) works exactly as on a developer machine.
#
# - Nothing here connects to, or knows about, the production farm_db. The container exists only for this job.
# - Passwords are generated per run, masked in the log and handed to the next steps through $GITHUB_ENV.
#   They are never written to a file in the repository and no repository secret is used.
# - Roles mirror the local setup: farm_db_admin (creates/drops schemas, not a superuser) and farm_app_user (DML only).
# - Extensions live in `public` (the tests put `public` last in search_path so extension functions resolve).
set -euo pipefail

: "${PGHOST:=localhost}" "${PGPORT:=5432}" "${PG_SUPER_PASSWORD:?service container superuser password is required}"
DB=farm_ci
APP_PW="$(openssl rand -hex 16)"
ADM_PW="$(openssl rand -hex 16)"
JWT_KEY="$(openssl rand -hex 32)"
echo "::add-mask::${APP_PW}"
echo "::add-mask::${ADM_PW}"
echo "::add-mask::${JWT_KEY}"

export PGPASSWORD="${PG_SUPER_PASSWORD}"
psql -v ON_ERROR_STOP=1 -h "$PGHOST" -p "$PGPORT" -U postgres -d postgres <<SQL
CREATE ROLE farm_db_admin LOGIN PASSWORD '${ADM_PW}';
CREATE ROLE farm_app_user LOGIN PASSWORD '${APP_PW}';
CREATE DATABASE ${DB} OWNER farm_db_admin;
SQL
psql -v ON_ERROR_STOP=1 -h "$PGHOST" -p "$PGPORT" -U postgres -d "$DB" <<SQL
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
GRANT USAGE ON SCHEMA public TO farm_app_user, farm_db_admin;
SQL

{
  echo "DATABASE_URL=postgresql+psycopg2://farm_app_user:${APP_PW}@${PGHOST}:${PGPORT}/${DB}"
  echo "TEST_DB_ADMIN_URL=postgresql+psycopg2://farm_db_admin:${ADM_PW}@${PGHOST}:${PGPORT}/${DB}"
  echo "JWT_SECRET_KEY=${JWT_KEY}"
} >> "$GITHUB_ENV"
echo "CI database ready (database ${DB}, roles farm_db_admin / farm_app_user)"
