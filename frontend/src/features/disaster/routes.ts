import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-DISASTER-01 재해 현황·정정·손실 (PC, /disaster; Sidebar leaf '재해 관리', screen_prefix SCR-DISASTER) needs DISASTER_VIEW; SCR-DISASTER-M-01 재해 발생 입력
// (mobile, /m/disaster/new, PD-35) needs DISASTER_CREATE. FR-DISASTER-01, 02, 04, 05. Permission = Permission seed (FARM_OWNER, FARM_MANAGER, FIELD_WORKER hold both).
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/disaster',
    name: 'disaster',
    component: () => import('./pages/DisasterPage.vue'),
    meta: { screenPrefix: 'SCR-DISASTER', permission: 'DISASTER_VIEW' },
    beforeEnter: requirePermission('DISASTER_VIEW'),
  },
  {
    path: '/m/disaster/new',
    name: 'disaster-mobile-new',
    component: () => import('./pages/DisasterQuickPage.vue'),
    meta: { screenPrefix: 'SCR-DISASTER-M-01', permission: 'DISASTER_CREATE' },
    beforeEnter: requirePermission('DISASTER_CREATE'),
  },
])

export default routes
