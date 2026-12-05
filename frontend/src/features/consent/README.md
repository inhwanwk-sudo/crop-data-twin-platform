# consent (WO-115): "데이터 이용 동의" tab of SCR-ACCOUNT-01

No route of its own. `account-tabs.ts` exports the tab (`key: 'consent'`, `permission: 'CONSENT_VIEW'`, lazy `loader`); `features/farm_business`
(WO-112) collects it with `import.meta.glob` and passes the selected account as prop `farm`. `features/farm_business` is not modified.

- `components/ConsentTab.vue`: 데이터 이용 범위 (PATCH data-policy, reason required) · two `ConsentSection`s (익명통계 / AI 학습, separate items) · 동의 이력 (read-only table, newest first).
- `components/ConsentSection.vue`: current state + 동의 부여 / 동의 철회 (CONSENT_MANAGE only; unavailable-in-state = disabled with reason). Reuses `ReasonBox`/`SelectField` and the `fb-*` styles of farm_business (the tab only renders inside that screen).
- `rules.ts` (labels, action states, KST time, error text), `types.ts` (boundary parsing), `api.ts` (the five calls of API spec Core v1.26 14.1).
- Permission is read in the selected account from `/auth/me`: CONSENT_VIEW = FARM_OWNER, ACCOUNT_MANAGER; CONSENT_MANAGE = FARM_OWNER. Never requests price/payment/profit data.
Tests: `tests/frontend/unit/consent/`, `tests/frontend/e2e/consent/`.
