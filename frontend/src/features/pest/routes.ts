import type { NavigationGuard, RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'
import { useAccessStore } from '@/shell/access'

// SCR-PEST-01 병해충 발생 현황·정정 (PC, /pest; Sidebar leaf '병해충 관리', screen_prefix SCR-PEST) and SCR-PEST-02 AI 조언 검토 (PC, /pest/ai-reviews) need
// PEST_DISEASE_VIEW; SCR-PEST-M-01 병해충 발생 입력 (mobile, /m/pest/new) needs PEST_DISEASE_CREATE. FR-PEST-01~04.
// FIELD_WORKER has no access to the PC screens (screen spec register GG-10; the Sidebar keeps the leaf because /auth/me gives the role the permission): the entry
// goes to the mobile input screen of the field worker instead of a forbidden page. A user who also holds a manager role keeps the PC screens.
const pcOnly =
  (code: string, fieldWorkerTo: string): NavigationGuard =>
  async (to) => {
    const access = useAccessStore()
    await access.ensureLoaded()
    const forbidden = { name: 'forbidden', query: { from: to.fullPath } }
    if (!access.can(code)) return forbidden
    if (access.activeRoles.length > 0 && access.activeRoles.every((r) => r === 'FIELD_WORKER')) return access.can('PEST_DISEASE_CREATE') ? { path: fieldWorkerTo, replace: true } : forbidden
    return true
  }

const routes: RouteRecordRaw[] = withShell([
  {
    path: '/pest',
    name: 'pest',
    component: () => import('./pages/PestPage.vue'),
    meta: { screenPrefix: 'SCR-PEST', permission: 'PEST_DISEASE_VIEW' },
    beforeEnter: pcOnly('PEST_DISEASE_VIEW', '/m/pest/new'),
  },
  {
    path: '/pest/ai-reviews',
    name: 'pest-ai-reviews',
    component: () => import('./pages/PestReviewPage.vue'),
    meta: { screenPrefix: 'SCR-PEST-02', permission: 'PEST_DISEASE_VIEW' },
    beforeEnter: pcOnly('PEST_DISEASE_VIEW', '/m/pest/new'),
  },
  {
    path: '/m/pest/new',
    name: 'pest-mobile-new',
    component: () => import('./pages/PestQuickPage.vue'),
    meta: { screenPrefix: 'SCR-PEST-M-01', permission: 'PEST_DISEASE_CREATE' },
    beforeEnter: requirePermission('PEST_DISEASE_CREATE'),
  },
])

export default routes
