# farm_business (WO-112): SCR-ACCOUNT-01 영농경영계정 관리

Routes: `/account/farm-businesses` (inside the shell, Sidebar row `SCR-ACCOUNT`) and `/account/farm-businesses/new` (own page outside the
shell, for a user without any affiliation: FR-AUTH-23). Logic lives in `.ts` (`rules.ts`, `types.ts`, `api.ts`, `accountTabs.ts`) so it is type-checked.

## Adding a tab to the account detail panel (extension point, PD-32)

Another feature adds a tab to SCR-ACCOUNT-01 without touching this folder: create `src/features/<name>/account-tabs.ts` that exports `default`
(one tab or an array) or the named `accountTabs`:

```ts
import type { AccountTab } from '@/features/farm_business/accountTabs'
import ConsentTab from './components/ConsentTab.vue'
export default { key: 'consent', label: '데이터 이용 동의', permission: 'CONSENT_VIEW', component: ConsentTab } satisfies AccountTab
```

`collectAccountTabs()` gathers every `features/*/account-tabs.ts` with `import.meta.glob`. The component gets the prop `farm` (the selected
account, API field names). `loader: () => import('./X.vue')` may replace `component` (lazy). `permission` (optional) is checked against the
user's permissions in the SELECTED account (`/auth/me`); without it every viewer of the screen sees the tab. Keys must be unique and not
`info`, `verification`, `members` (the screen's own tabs); `order` sorts before the file path. A malformed export throws at start-up.
Tests: `tests/frontend/unit/farm_business/account_tabs.test.ts`.

## Lists (WO-112c, ADR-0170)

- 구성원·역할 tab: `GET /farm-businesses/{id}/members` (AUTH_ROLE_GRANT: FARM_OWNER, SYS_ADMIN). One line per role row (`user_farm_role_id` revokes it: `POST /users/{app_user_id}/roles/{user_farm_role_id}/revoke`), phone masked by the server; the grant target is a select of the ACTIVE members (no UUID typing); the list is re-read after every write. A platform SYS_ADMIN without a membership in the account sees it read-only. ACCOUNT_MANAGER has no tab (explained in the info tab).
- 자격 검증 tab: `GET /farm-businesses/{id}/verifications` (ACCOUNT_VERIFY) on open; the WO-112 `external-id` workaround is not used any more. Requester decision rule from `requested_by`.
- 승인 대기(시스템 관리자) section above the account list: `GET /verifications?status=PENDING` (platform SYS_ADMIN, self declarations only), approve / reject with a required reason; the requester cannot decide (disabled + reason).
