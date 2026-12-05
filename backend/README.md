# Backend (FastAPI)

Scaffolding from WO-002. Domain WOs add `app/modules/<name>/router.py` (exposing `router: APIRouter`); it is
registered automatically under `/api/v1`. `app/main.py` and `app/core/` are frozen after W0 (changes go through a
change request in the RESULT file).

## Environment variable names (values live in the git-ignored `.env`, never in code or logs)

| Name | Use |
|---|---|
| `DATABASE_URL` | required; application account (DML only) |
| `DEV_SCHEMA` | schema the dev server uses (`test_<8 hex>`); without it DB-backed requests refuse to run (no `public` fallback) |
| `TEST_DB_ADMIN_URL` | tests/tooling only: creates and drops throwaway schemas |
| `JWT_SECRET_KEY`, `UPLOAD_ROOT` | optional until WO-003 / WO-007 |

`farm_db` `public` data is never read or written by the app or tests (PD-21). Create a dev schema with
`python -m app.db.devschema create` (run in `backend/`), put the printed name in `.env` as `DEV_SCHEMA`.

## Run

```
cd backend
python -m uvicorn app.main:create_app --factory --reload
# GET /api/v1/health -> {"status":"ok"}
```

## Tests, lint, types (run from the repository root)

```
python -m pytest tests/backend/unit/core -p no:cacheprovider --junitxml=reports/junit-unit.xml
ruff check backend
mypy backend/app/core
```

`reports/junit-*.xml` is regenerated on every run and git-ignored. Do not commit it, do not hand-edit it. Use one
file per suite (`junit-unit.xml`, `junit-db.xml`, ...). Test names carry the case id (`TC-...`) and traceable code
carries `# @trace FR-xxx` (docs/traceability/CONVENTION.md); the `trace` pytest marker is registered in
`tests/backend/conftest.py`. Foundation tests in WO-002 intentionally carry no TC ids.

`ruff` and `mypy` settings are in `backend/pyproject.toml`. `mypy backend/app/core` from the root runs with mypy
defaults (the config file is not picked up from the root); `core/` therefore avoids importing the untyped psycopg2
tooling directly (`core/dbtools.py` binds it late).

## Error model (API spec Core v1.26 section 0.5.2)

Every 4xx/5xx body: `{"error_code", "message", "field_errors": [{"field","code","message"}], "correlation_id"}`.
Raise `app.core.errors.AppError(code, message, field_errors=[...])`. FastAPI 422 validation errors become
`400 VALIDATION_FAILED` (submitted values are not echoed). The `X-Correlation-ID` response header equals the body
`correlation_id`; a safe incoming `X-Correlation-ID` (`[A-Za-z0-9_-]{8,64}`) is kept, otherwise a new id is made.
Request/response bodies and query strings are never logged.

Database: use the `db_conn` dependency (`app.core.db`) for one transaction per request (commit on success, rollback
on any exception).
