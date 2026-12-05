# frontend (WO-008)

Vue 3 + TypeScript + Vite. PC admin and mobile PWA share one codebase but not one layout (ADR-0009): features own their PC and mobile pages.

## Commands (run in `frontend/`)

| Task | Command | Output |
|---|---|---|
| Dev server (proxies `/api` to `127.0.0.1:8000`) | `npm run dev` | |
| Dev server without a backend (mock API) | `VITE_API_MOCK=1 npm run dev` | |
| Build | `npm run build` | `dist/` |
| Type check (`.ts` only, see below) | `npm run typecheck` and `npx tsc --noEmit -p ../tests/frontend/tsconfig.json` | |
| Unit tests | `npx vitest run` | `reports/junit-fe-unit.xml` |
| E2E (desktop 1280x800 + mobile 390x844) | `npx playwright test` | `reports/junit-fe-e2e.xml` |

Mock sample users: `farmer01` / `password1` (success), `locked01` (423), `ratelimit01` (429); five wrong passwords lock any user (423).

## Layout

```
src/app/        App.vue, router.ts (collectRoutes, guard, safeRedirect)
src/api/        client.ts (401 refresh x1, single-flight), errors.ts (spec 0.5.2), idempotency.ts, concurrency.ts, mock.ts
src/stores/     Pinia stores (auth: tokens in memory only)
src/components/ catalog components only (BaseButton, BaseInput, PasswordInput, BaseBanner)
src/features/<name>/  routes.ts (default-exports RouteRecordRaw[], auto-registered), pages/, components/, api.ts
src/styles/     tokens.css (copy of docs/design/ui/design-tokens.css, do not edit), base.css, components.css
src/sw/         service-worker registration (no caching yet: WO-223)
```

Adding a screen = adding `src/features/<name>/routes.ts`. Never edit `router.ts` for that. Routes are login-protected unless `meta: { public: true }`.

## Tests

Tests live in the repo-level `tests/frontend/` (PD-19): `unit/*.test.ts` (Vitest, node environment) and `e2e/*.spec.ts` (Playwright).

- jsdom/happy-dom are not approved packages, so components are checked by server-side rendering in Vitest plus Playwright in a real browser.
- E2E runs against the Vite dev server with `VITE_API_MOCK=1` until the real auth backend passes qa.
- Test-name rule for case-bound tests (W1 and later): `TC-FR-<DOM>-<NN>-<NN>-E2E: <description>` for Playwright (`TC-FR-...-FE` for unit), exactly the ID defined in `docs/traceability/test_cases.csv`, and an `@trace FR-xxx` comment in the file. WO-008 foundation tests deliberately carry no `TC-` prefix because they claim no case.
- Accessibility helper: `tests/frontend/support/a11y.ts` (`seriousA11yViolations(page)`, axe wcag2a/2aa/21a/21aa).

## Type checking

`typescript` is installed; `vue-tsc` is not (not on the approved list). `tsc --noEmit` checks every `.ts` file and treats `.vue` imports as opaque components. Keep logic in `.ts` files (as `loginRules.ts`) so it is type-checked; `.vue` files stay thin.


## Current user, farms, permissions (WO-010b, ADR-0162)

- `src/shell/access.ts` (`useAccessStore`) reads `GET /auth/me` right after login (a sync watcher on the auth store), again after a silent token refresh (`auth.refreshCount`), and on demand (`ensureLoaded()` for the route guard, `reload()` for the retry buttons). No probe of `/role-permissions` any more.
- `can(code)` is true only when the status is `ready` and the ACTIVE farm's server-computed list holds the code (any of the user's roles in that farm). Not loaded, loading or failed = false (fail-closed). The API remains the final judge; the UI only hides/blocks for convenience.
- `activeFarmId` lives in memory (tokens are memory-only, so a reload logs out anyway): the first membership by default, switchable in the header (`FarmSwitcher`) when the user has several farms; a reload keeps the choice while the farm still exists.
- No membership: the shell shows `NoMembershipNotice` instead of the screen (wording provisional). `/auth/me` failure: banner with retry; `requirePermission` ends on `/forbidden`, which then says "could not check permissions" with a retry that re-enters the turned-away URL.
- One API client: `auth.api()` returns the client bound in `main.ts` (the old `shell/apiClient.ts` copy is gone). In mock mode (`VITE_API_MOCK=1`) only login/refresh/logout are served by the in-repo mock; everything else uses real `fetch`, so Playwright fakes `/auth/me` and `/nav-menu-items` at the network boundary.
- Feature routes: `withShell([...])` + `meta: { screenPrefix, permission }` + `beforeEnter: requirePermission(code)`. The home route `/` is inside the shell (`SCR-HOME`).
- Real-backend run for this: `playwright.real.config.ts` runs `tests/frontend/e2e-real/me_real.spec.ts` with `E2E_USERS_JSON` (OWNER, WORKER, NOAFF, MULTI, CONSULT; throwaway users of a `test_<hex>` dev schema, env only). Windows: start from a path with an upper-case drive letter (`D:\...`), otherwise Vite loads some modules twice (`instanceof ApiError` fails).

## Auth contract (WO-008b, ADR-0160/0161)

- Login/refresh response `{access_token, refresh_token, token_type:"Bearer", expires_in:900}`; logout posts `{refresh_token}` (no bearer) and gets 204.
- The client refreshes only on `401 TOKEN_EXPIRED` (once, shared by concurrent requests, then retries the original request once). `AUTH_REQUIRED`, any other 401, a denied/malformed refresh, or a second 401 clears the session and routes to /login. A network failure during refresh keeps the session (offline is not an auth failure).
- Real-backend login E2E: `cd backend && python -m app.db.devschema create` (put the name in `.env` as DEV_SCHEMA), create a throwaway user in that schema, start `python -m uvicorn app.main:create_app --factory`, then
  `E2E_USER_ID=... E2E_PASSWORD=... npx playwright test -c playwright.real.config.ts` (JUnit: `reports/junit-fe-e2e-real.xml`). Drop the schema afterwards.


## Global access of the platform SYS_ADMIN (WO-111b, ADR-0171)

- `/auth/me` now carries `user.primary_role_code` (display aid) and `global_permissions` (server-computed, non-empty only for an active `primary_role_code = SYS_ADMIN`). `parseMe` reads both; a missing field means null / `[]` (fail-closed), a malformed one is an error.
- `access.can(code)` = active farm's codes UNION `global_permissions`. A farm-bound code is never in `global_permissions`, so farm screens still need an active farm (ADR-0163). `canInActiveFarm(code)` excludes the global codes. `isPlatformAdmin` (primary_role_code) replaces the old "SYS_ADMIN role anywhere in memberships" hint in the guards of SCR-ACCOUNT-01/-06 and the invitation supervision screen; `hasGlobalAccess` = global list non-empty.
- The shell shows the "no affiliation" notice only when `/auth/me` answered with no farm AND no global permission (`access.noAffiliation`); a farm-less SYS_ADMIN gets the Sidebar (entries of the global codes), the home explanation and, on a farm-bound URL, the "농가를 선택해야 하는 화면입니다" page. A failed `/auth/me` grants nothing (not even the global codes).
- Test fakes add the two fields through `tests/frontend/e2e/menu/support/meContract.ts`.
