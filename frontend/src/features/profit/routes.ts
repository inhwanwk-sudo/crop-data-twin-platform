import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// DOM-18 profit (PC only, no mobile screen: ADR-0009). The Sidebar leaf '손익 분석' (nav_menu screen_prefix SCR-PROFIT) opens SCR-PROFIT-01, the per-cycle
// profit detail; entry points also include SCR-CYCLE-02 and the home dashboard chart (?crop_cycle_id= pre-selects the cycle). PROFIT_VIEW = FARM_OWNER,
// FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER. FIELD_WORKER, CONSULTANT and SYS_ADMIN hold none: no menu entry, a direct URL ends on the forbidden
// page and nothing is requested. WO-323's channel comparison links here automatically once a route with screenPrefix 'SCR-PROFIT' exists.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/profit',
    name: 'profit',
    component: () => import('./pages/ProfitPage.vue'),
    meta: { screenPrefix: 'SCR-PROFIT', permission: 'PROFIT_VIEW' },
    beforeEnter: requirePermission('PROFIT_VIEW'),
  },
])

export default routes
