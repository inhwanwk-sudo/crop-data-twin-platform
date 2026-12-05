import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// DOM-17 settlement (PC only, no mobile screen: ADR-0009). The Sidebar leaf '정산 관리' (nav_menu screen_prefix SCR-SETTLE) opens 정산 확정 (SCR-SETTLE-01);
// 입금 기록·미수금 (SCR-SETTLE-02) is reached from it (the seed has one sub-menu for the two screens, see RESULT-WO-324). Both need SETTLEMENT_VIEW (the
// spec's read permission; FARM_OWNER and ACCOUNT_MANAGER hold it): FARM_MANAGER, SALES_MANAGER, FIELD_WORKER, CONSULTANT and SYS_ADMIN get no menu entry and a
// direct URL ends on the forbidden page with nothing requested. The actions inside check SETTLEMENT_CONFIRM / SETTLEMENT_CANCEL / SETTLEMENT_CREATE.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/settlements',
    name: 'settlements',
    component: () => import('./pages/SettlementConfirmPage.vue'),
    meta: { screenPrefix: 'SCR-SETTLE', permission: 'SETTLEMENT_VIEW' },
    beforeEnter: requirePermission('SETTLEMENT_VIEW'),
  },
  {
    path: '/settlements/payments',
    name: 'settlement-payments',
    component: () => import('./pages/PaymentsPage.vue'),
    meta: { screenPrefix: 'SCR-SETTLE-02', permission: 'SETTLEMENT_VIEW' },
    beforeEnter: requirePermission('SETTLEMENT_VIEW'),
  },
])

export default routes
