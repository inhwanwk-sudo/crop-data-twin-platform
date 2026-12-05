// @trace FR-MENU-01
// Expected Sidebar sub-menu count per role, as the corrected TC-FR-MENU-01-15 defines it (QA-D-034, QA-WO-119 appendix A):
//   visible sub-menus = seeded sub-menus (26) - sub-menus whose implemented screen route requires a permission the role does not hold.
// nav_menu rows carry no permission_code (WO-010 item 3); the route's `meta.permission` decides. When a screen WO adds or changes a
// route permission, update ROUTE_PERMISSION_BY_NAV_PREFIX below (one line) - the counts follow by rule, the W1 snapshot is only a check.
import { seedItems } from './fakeBackend'
import { GLOBAL_CODES, meContract } from './meContract'
import { SEED_PERMISSIONS } from './seedPermissions'

export const SEEDED_SUBMENUS = 26

/** Sub-menu `screen_prefix` (DDL 12 + DDL 17 seed) -> permission of its route (frontend/src/features/<name>/routes.ts). Absent = no permission. */
export const ROUTE_PERMISSION_BY_NAV_PREFIX: Record<string, string> = {
  'SCR-FIELD': 'FIELD_VIEW', // features/field/routes.ts
  'SCR-CYCLE': 'CROP_CYCLE_VIEW', // features/crop_cycle/routes.ts (WO-221)
  'SCR-PLAN': 'WORK_PLAN_CREATE', // features/work_plan/routes.ts (WO-222; FIELD_WORKER holds only WORK_PLAN_VIEW and uses SCR-HOME-M-01)
  'SCR-WORK': 'WORK_PLAN_UPDATE', // features/work_log_admin/routes.ts (WO-224; FIELD_WORKER holds WORK_LOG_VIEW/UPDATE but corrects own logs on SCR-WORK-M-01)
  'SCR-EQUIP': 'EQUIPMENT_VIEW', // features/equipment/routes.ts (WO-228; FIELD_WORKER holds only EQUIPMENT_CREATE)
  'SCR-LABOR': 'LABOR_MANAGE', // features/labor/routes.ts (WO-226; FIELD_WORKER holds only LABOR_CREATE)
  'SCR-MATERIAL': 'MATERIAL_MANAGE', // features/material/routes.ts (WO-225; FIELD_WORKER holds only MATERIAL_CREATE and uses the mobile rows)
  'SCR-COST': 'COST_VIEW', // features/cost/routes.ts (WO-321; COST_VIEW = FARM_OWNER, FARM_MANAGER, ACCOUNT_MANAGER; FIELD_WORKER and SYS_ADMIN hold none)
  'SCR-SALE': 'SALES_VIEW', // features/sales/routes.ts (WO-323; SALES_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER; FIELD_WORKER, CONSULTANT and SYS_ADMIN hold none)
  'SCR-SETTLE': 'SETTLEMENT_VIEW', // features/settlement/routes.ts (WO-324; SETTLEMENT_VIEW = FARM_OWNER, ACCOUNT_MANAGER; FARM_MANAGER, SALES_MANAGER (confirm only), FIELD_WORKER, CONSULTANT and SYS_ADMIN hold none)
  'SCR-PROFIT': 'PROFIT_VIEW', // features/profit/routes.ts (WO-325; PROFIT_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER; FIELD_WORKER, CONSULTANT and SYS_ADMIN hold none)
  'SCR-CLOSE': 'CLOSE_PERIOD_REOPEN_REQUEST', // features/close_period/routes.ts (WO-326; CLOSE_PERIOD_REOPEN_REQUEST = FARM_OWNER, FARM_MANAGER; execute buttons need CLOSE_PERIOD_CLOSE = FARM_OWNER; SYS_ADMIN reaches SCR-CLOSE-02 by URL only; FIELD_WORKER, SALES_MANAGER, ACCOUNT_MANAGER and CONSULTANT hold none)
  'SCR-HARV': 'HARVEST_VIEW', // features/harvest/routes.ts (WO-322; HARVEST_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER; SYS_ADMIN, SALES_MANAGER, ACCOUNT_MANAGER and CONSULTANT hold none)
  'SCR-GROW': 'GROWTH_VIEW', // features/growth/routes.ts (WO-421; GROWTH_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER, CONSULTANT; SYS_ADMIN, SALES_MANAGER and ACCOUNT_MANAGER hold none; FIELD_WORKER keeps the leaf, its /growth entry goes to SCR-GROW-M-01)
  'SCR-PEST': 'PEST_DISEASE_VIEW', // features/pest/routes.ts (WO-422; PEST_DISEASE_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER, CONSULTANT; SYS_ADMIN, SALES_MANAGER and ACCOUNT_MANAGER hold none; FIELD_WORKER keeps the leaf, its /pest entry goes to SCR-PEST-M-01)
  'SCR-DISASTER': 'DISASTER_VIEW', // features/disaster/routes.ts (WO-423; DISASTER_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER; SYS_ADMIN, SALES_MANAGER, ACCOUNT_MANAGER and CONSULTANT hold none)
  'SCR-QUAL': 'QUALITY_VIEW', // features/quality/routes.ts (WO-424; QUALITY_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER, CONSULTANT; ACCOUNT_MANAGER, FIELD_WORKER and SYS_ADMIN hold none)
  'SCR-RISK': 'MARKET_RISK_VIEW', // features/market_risk/routes.ts (WO-427; MARKET_RISK_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER; FIELD_WORKER, ACCOUNT_MANAGER, CONSULTANT and SYS_ADMIN hold none)
  'SCR-STORE': 'STORAGE_VIEW', // features/storage/routes.ts (WO-425; STORAGE_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER, CONSULTANT; SYS_ADMIN, SALES_MANAGER and ACCOUNT_MANAGER hold none)
  'SCR-MASTER': 'CODE_MASTER_VIEW', // features/master/routes.ts
  'SCR-ACCOUNT': 'ACCOUNT_MANAGE', // features/farm_business/routes.ts
  'SCR-AUTHROLE': 'AUTH_ROLE_GRANT', // features/authrole/routes.ts
  'SCR-MASTER-05': 'OTP_PROVIDER_MANAGE', // features/otp_provider/routes.ts
  'SCR-MENU': 'NAV_MENU_MANAGE', // features/menu/routes.ts
}

/**
 * WO-428: sub-menus hidden from a user whose active roles are all FIELD_WORKER although the route permission is held (shell/navTree.ts FIELD_WORKER_ONLY_HIDDEN):
 * the PC screens SCR-PEST and SCR-GROW redirect a field worker to the mobile screens (RESULT-WO-421, RESULT-WO-422). Every other role keeps them by the permission rule.
 */
export const FIELD_WORKER_ONLY_HIDDEN_PREFIXES = ['SCR-PEST', 'SCR-GROW']

/** Codes the role holds in the UI: the active farm's seed set UNION the SYS_ADMIN global set (ADR-0171). */
export function heldCodes(role: string): Set<string> {
  const held = new Set<string>(SEED_PERMISSIONS[role] ?? [])
  for (const c of meContract([role]).global_permissions) held.add(c)
  return held
}

/** Prefixes hidden from `role` (the screen route's permission is missing). */
export function hiddenPrefixes(role: string): string[] {
  const held = heldCodes(role)
  return Object.entries(ROUTE_PERMISSION_BY_NAV_PREFIX)
    .filter(([prefix, code]) => !held.has(code) || (role === 'FIELD_WORKER' && FIELD_WORKER_ONLY_HIDDEN_PREFIXES.includes(prefix)))
    .map(([prefix]) => prefix)
}

export function expectedLeafCount(role: string): number {
  return SEEDED_SUBMENUS - hiddenPrefixes(role).length
}

/**
 * Visible groups: the 7 seeded groups minus a group whose every sub-menu is hidden (the shell hides an emptied group, see TC-FR-MENU-01-12:
 * a role without NAV_MENU_MANAGE has no 설정 group). The seeded tree is the fake backend's mirror of DDL 12 + 17.
 */
export function expectedGroupCount(role: string): number {
  const hidden = new Set(hiddenPrefixes(role))
  const items = seedItems()
  const groups = items.filter((i) => i.parent_id === null)
  return groups.filter((g) => {
    const kids = items.filter((i) => i.parent_id === g.nav_menu_id)
    return !(kids.length > 0 && kids.every((k) => k.screen_prefix !== null && hidden.has(k.screen_prefix)))
  }).length
}

/**
 * Snapshot (observed on the real backend, DDL 18+23 seed); a check on the rule, not the rule itself. The name is kept (imported by specs) but the
 * values are the MERGED end-of-W2 state (WO-229, QA-WO-229 section 5): FARM_OWNER 25 and FARM_MANAGER 22 never changed, SYS_ADMIN 18 and
 * FIELD_WORKER 17 once SCR-CYCLE, SCR-PLAN, SCR-WORK, SCR-EQUIP, SCR-LABOR and SCR-MATERIAL are all in ROUTE_PERMISSION_BY_NAV_PREFIX.
 * The 19/18 quoted in RESULT-WO-225 and the 20/19 in RESULT-WO-226 were intermediate values of parallel WOs, not final ones.
 * WO-321 (2026-11-29) added SCR-COST (COST_VIEW): SYS_ADMIN 18 -> 17 and FIELD_WORKER 17 -> 16; FARM_OWNER 25 and FARM_MANAGER 22 hold COST_VIEW and do not change
 * WO-323 (2026-11-29) added SCR-SALE (SALES_VIEW): SYS_ADMIN 17 -> 16 and FIELD_WORKER 16 -> 15; FARM_OWNER 25 and FARM_MANAGER 22 hold SALES_VIEW and do not change.
 * WO-322 (2026-11-29) added SCR-HARV (HARVEST_VIEW): SYS_ADMIN 16 -> 15; FIELD_WORKER 15 stays (it holds HARVEST_VIEW), FARM_OWNER 25 and FARM_MANAGER 22 hold it and do not change.
 * WO-324 (2026-11-29) added SCR-SETTLE (SETTLEMENT_VIEW): SYS_ADMIN 15 -> 14, FARM_MANAGER 22 -> 21 and FIELD_WORKER 15 -> 14; FARM_OWNER 25 holds SETTLEMENT_VIEW and does not change.
 * WO-325 (2026-11-29) added SCR-PROFIT (PROFIT_VIEW): SYS_ADMIN 14 -> 13 and FIELD_WORKER 14 -> 13; FARM_OWNER 25 and FARM_MANAGER 21 hold PROFIT_VIEW and do not change.
 * WO-326 (2026-11-29) added SCR-CLOSE (CLOSE_PERIOD_REOPEN_REQUEST): SYS_ADMIN 13 -> 12 and FIELD_WORKER 13 -> 12; FARM_OWNER 25 and FARM_MANAGER 21 hold CLOSE_PERIOD_REOPEN_REQUEST and do not change.
 * WO-422 (2026-12-03) added SCR-PEST (PEST_DISEASE_VIEW): SYS_ADMIN 12 -> 11; FARM_OWNER 25, FARM_MANAGER 21 and FIELD_WORKER 12 hold PEST_DISEASE_VIEW and do not change (merged on top of the then-current values; a parallel W4 WO merges its own row the same way).
 * WO-423 (2026-12-03) added SCR-DISASTER (DISASTER_VIEW): SYS_ADMIN 11 -> 10; FARM_OWNER 25, FARM_MANAGER 21 and FIELD_WORKER 12 hold DISASTER_VIEW and do not change (merged on top of the WO-422 values after re-reading this file).
 * WO-427 (2026-12-03) added SCR-RISK (MARKET_RISK_VIEW): SYS_ADMIN 10 -> 9 and FIELD_WORKER 12 -> 11; FARM_OWNER 25 and FARM_MANAGER 21 hold MARKET_RISK_VIEW and do not change (merged on top of the WO-423 values after re-reading this file).
 * WO-421 (2026-12-03) added SCR-GROW (GROWTH_VIEW): SYS_ADMIN 9 -> 8; FARM_OWNER, FARM_MANAGER and FIELD_WORKER hold GROWTH_VIEW and do not change (merged on top of the values read just before editing; a parallel W4 WO merges its own row the same way).
 * WO-424 (2026-12-03) added SCR-QUAL (QUALITY_VIEW): SYS_ADMIN 8 -> 7 and FIELD_WORKER 11 -> 10; FARM_OWNER 25 and FARM_MANAGER 21 hold QUALITY_VIEW and do not change (merged on top of the values read just before editing, after WO-421's SYS_ADMIN 8).
 * WO-425 (2026-12-03) added SCR-STORE (STORAGE_VIEW): SYS_ADMIN 7 -> 6; FARM_OWNER 25, FARM_MANAGER 21 and FIELD_WORKER 10 hold STORAGE_VIEW and do not change (merged on top of the values read just before editing; a parallel W4 WO merges its own row the same way).
 * WO-428 (2026-12-03, final W4 value, single-run WO after WO-421..427): FIELD_WORKER hides SCR-PEST and SCR-GROW by the new field-worker-only exclusion although it holds their view permissions: 10 -> 8.
 *   FINAL SNAPSHOT: FARM_OWNER 25, FARM_MANAGER 21, FIELD_WORKER 8, SYS_ADMIN 6 (SALES_MANAGER, ACCOUNT_MANAGER and CONSULTANT follow the rule only).
 * (merged on top of the then-current values; later W3 screen WOs merge their own rows the same way).
 * Verified: mock (menu_screen.spec.ts 28/28) and real backend (menu_real.real.ts 8/8, 2026-11-27).
 */
export const W1_SNAPSHOT: Record<string, number> = { FARM_OWNER: 25, SYS_ADMIN: 6, FARM_MANAGER: 21, FIELD_WORKER: 8 }

export { GLOBAL_CODES }
