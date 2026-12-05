import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-HARV-01 수확 현황 조회 (PC, /harvest; Sidebar leaf '수확 관리', screen_prefix SCR-HARV) needs HARVEST_VIEW; SCR-HARV-M-01 수확 기록 입력
// (mobile, /m/harvest/new, PD-35) needs HARVEST_CREATE. FR-HARV-01~05. Permission = Permission seed (FARM_OWNER, FARM_MANAGER, FIELD_WORKER hold both).
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/harvest',
    name: 'harvest',
    component: () => import('./pages/HarvestPage.vue'),
    meta: { screenPrefix: 'SCR-HARV', permission: 'HARVEST_VIEW' },
    beforeEnter: requirePermission('HARVEST_VIEW'),
  },
  {
    path: '/m/harvest/new',
    name: 'harvest-mobile-new',
    component: () => import('./pages/HarvestQuickPage.vue'),
    meta: { screenPrefix: 'SCR-HARV-M-01', permission: 'HARVEST_CREATE' },
    beforeEnter: requirePermission('HARVEST_CREATE'),
  },
])

export default routes
