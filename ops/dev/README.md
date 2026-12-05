# ops/dev (WO-000)
- Check the environment: `python ops/dev/check_env.py` (prints PASS/FAIL only, never values).
- Variable names are in `.env.example`; real values go in `.env` (git-ignored). Never write values into code, logs or docs.
- Backend: `pip install -r backend/requirements.lock` (direct deps in `requirements.txt`). Frontend: `cd frontend && npm ci`, then `npx playwright install chromium`.
- DB: use the existing `farm_db`. The `public` schema is untouchable (no data reads or writes). Verification and integration tests run only in a temporary schema `test_<random>` created with `TEST_DB_ADMIN_URL` and dropped with `DROP SCHEMA ... CASCADE` at the end.
- App/test search_path is `<temp schema>, public` (PostGIS/uuid-ossp live in public). There is no superuser: no CREATE EXTENSION/ROLE/DATABASE.
- `DATABASE_URL` (farm_app_user, DML only) must never be used to write to public. DDL 19 goes to the temp schema only (public needs a separate Gate 5 approval).
