import type { NavigationGuard, RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'
import { useAccessStore } from '@/shell/access'

// SCR-GROW-01 생육조사 현황·정정 (PC, /growth; Sidebar leaf '생육 관리', screen_prefix SCR-GROW) and SCR-GROW-02 작형별 생육·수확·품질 요약 (PC, /growth/summary) need GROWTH_VIEW;
// SCR-GROW-M-01 생육조사 입력 (mobile, /m/growth/new) needs GROWTH_CREATE. FR-GROW-01~04.
// FIELD_WORKER has no access to the PC screens (screen spec register GG-05; the Sidebar keeps the leaf because /auth/me gives the role the permission): the entry goes to the mobile
// input screen of the field worker instead of a forbidden page. A user who also holds a manager role keeps the PC screens. (Same rule as SCR-PEST-01, WO-422.)
const pcOnly =
  (code: string, fieldWorkerTo: string): NavigationGuard =>
  async (to) => {
    const access = useAccessStore()
    await access.ensureLoaded()
    const forbidden = { name: 'forbidden', query: { from: to.fullPath } }
    if (!access.can(code)) return forbidden
    if (access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER')) return access.can('GROWTH_CREATE') ? { path: fieldWorkerTo, replace: true } : forbidden
    return true
  }

const routes: RouteRecordRaw[] = withShell([
  {
    path: '/growth',
    name: 'growth',
    component: () => import('./pages/GrowthPage.vue'),
    meta: { screenPrefix: 'SCR-GROW', permission: 'GROWTH_VIEW' },
    beforeEnter: pcOnly('GROWTH_VIEW', '/m/growth/new'),
  },
  {
    path: '/growth/summary',
    name: 'growth-summary',
    component: () => import('./pages/GrowthSummaryPage.vue'),
    meta: { screenPrefix: 'SCR-GROW-02', permission: 'GROWTH_VIEW' },
    beforeEnter: pcOnly('GROWTH_VIEW', '/m/growth/new'),
  },
  {
    path: '/m/growth/new',
    name: 'growth-mobile-new',
    component: () => import('./pages/GrowthQuickPage.vue'),
    meta: { screenPrefix: 'SCR-GROW-M-01', permission: 'GROWTH_CREATE' },
    beforeEnter: requirePermission('GROWTH_CREATE'),
  },
])

export default routes
