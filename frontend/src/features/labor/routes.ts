import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-LABOR-01 인력 표준단가 관리 (PC only, FR-LABOR-04/06/07). The Sidebar leaf '인력 관리' (nav_menu screen_prefix SCR-LABOR) links here.
// Only LABOR_MANAGE holders (FARM_OWNER, FARM_MANAGER) enter; every other role has no entry and a direct URL ends on /forbidden.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/labor',
    name: 'labor-rates',
    component: () => import('./pages/LaborRatePage.vue'),
    meta: { screenPrefix: 'SCR-LABOR', permission: 'LABOR_MANAGE' },
    beforeEnter: requirePermission('LABOR_MANAGE'),
  },
])

export default routes
