import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-MATERIAL-01 (자재 재고 관리, PC, FR-MATERIAL-01~05·07·08). The Sidebar leaf '자재 관리' (nav_menu screen_prefix SCR-MATERIAL)
// opens it. The spec gives the whole screen to MATERIAL_MANAGE (FARM_OWNER, FARM_MANAGER); everyone else has no menu entry and a
// direct URL ends on the forbidden page.
// SCR-WORK-M-01 material rows (mobile, PD-35 route convention /m/...): /m/work/:workLogId/materials. Needs MATERIAL_CREATE, which
// FIELD_WORKER holds. It is not a Sidebar leaf; WO-223 (mobile work log) can embed the same row form.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/materials',
    name: 'material',
    component: () => import('./pages/MaterialPage.vue'),
    meta: { screenPrefix: 'SCR-MATERIAL', permission: 'MATERIAL_MANAGE' },
    beforeEnter: requirePermission('MATERIAL_MANAGE'),
  },
  {
    path: '/m/work/:workLogId/materials',
    name: 'material-rows-mobile',
    component: () => import('./pages/MobileMaterialPage.vue'),
    meta: { screenPrefix: 'SCR-WORK-M-01-MATERIAL', permission: 'MATERIAL_CREATE' },
    beforeEnter: requirePermission('MATERIAL_CREATE'),
  },
])

export default routes
