import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-COST-01 비용 현황 (COST_VIEW: FARM_OWNER, FARM_MANAGER, ACCOUNT_MANAGER; FIELD_WORKER has none) = Sidebar leaf '비용 관리' (screen_prefix SCR-COST).
// SCR-COST-02 비용 등록 (COST_CREATE: FARM_OWNER, FARM_MANAGER) has its own prefix and is reached from SCR-COST-01 / SCR-EQUIP-01 (not a menu leaf).
// FR-COST-01~09, FR-EQUIP-03.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/cost',
    name: 'cost',
    component: () => import('./pages/CostPage.vue'),
    meta: { screenPrefix: 'SCR-COST', permission: 'COST_VIEW' },
    beforeEnter: requirePermission('COST_VIEW'),
  },
  {
    path: '/cost/new',
    name: 'cost-new',
    component: () => import('./pages/CostRegisterPage.vue'),
    meta: { screenPrefix: 'SCR-COST-02', permission: 'COST_CREATE' },
    beforeEnter: requirePermission('COST_CREATE'),
  },
])

export default routes
