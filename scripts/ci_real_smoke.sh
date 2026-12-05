#!/usr/bin/env bash
# PR-stage smoke of the five core business flows against the REAL backend (test strategy section 6; QA-D-097, WO-435).
#
# Runs tests/frontend/e2e/smoke/real_driver.py, which: takes reports/real-backend-8000.lock, builds a throwaway schema
# test_<hex> from the DDL files, seeds users with random passwords (process environment only), starts uvicorn on
# 127.0.0.1:8000 and Vite on 5201, runs smoke_w5_chain.real.ts with Playwright, drops the schema and releases the lock.
# The login IP limit is NOT bypassed: the browser and the API both come from 127.0.0.1.
#
# Why this is not `npx playwright test smoke`: the folder holds *.real.ts files only. The default config
# (frontend/playwright.config.ts, mock-API mode) matches *.spec.ts, so that command selects 0 tests. The driver writes
# its own config with testMatch for the real spec.
#
# Needs in the environment (set by .github/scripts/db_bootstrap.sh through $GITHUB_ENV): DATABASE_URL, TEST_DB_ADMIN_URL.
# The driver generates the JWT key per run. Nothing here reads or writes a secret value to a file.
# Exit code: the Playwright exit code (non-zero fails the job); 3 = lock held, 2 = uvicorn did not start.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
: "${DATABASE_URL:?DATABASE_URL is required}" "${TEST_DB_ADMIN_URL:?TEST_DB_ADMIN_URL is required}"

SPEC="${1:-smoke_w5_chain.real.ts}"
JUNIT="${2:-junit-fe-real-smoke.xml}"

mkdir -p reports

# real_driver.py starts Playwright as `npx.cmd` (it was written on Windows). On Linux a tiny shim of that name on PATH
# forwards to `npx`; the test file itself stays untouched.
if ! command -v npx.cmd >/dev/null 2>&1; then
  SHIM_DIR="$(mktemp -d)"
  printf '#!/usr/bin/env bash\nexec npx "$@"\n' > "$SHIM_DIR/npx.cmd"
  chmod +x "$SHIM_DIR/npx.cmd"
  export PATH="$SHIM_DIR:$PATH"
fi

set +e
python tests/frontend/e2e/smoke/real_driver.py "$SPEC" "$JUNIT"
rc=$?
set -e

# Safety net: a driver killed by the runner timeout leaves the lock behind; the runner is discarded anyway, but say so.
if [ -f reports/real-backend-8000.lock ]; then
  echo "::warning::reports/real-backend-8000.lock still present after the driver exit (rc=${rc})"
fi
exit "$rc"
