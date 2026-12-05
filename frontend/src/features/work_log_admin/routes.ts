import type { RouteRecordRaw } from 'vue-router'
import { useAccessStore } from '@/shell/access'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-WORK-01 작업일지 조회/수정(관리자) and SCR-WORK-02 작업일지 정정이력, FR-WORK-05~10. The Sidebar leaf '작업 관리'
// (nav_menu screen_prefix SCR-WORK) opens SCR-WORK-01; SCR-WORK-02 has its own prefix and is reached from the detail panel.
// The spec gives both screens to FARM_OWNER and FARM_MANAGER only (등록부 CG-21: FIELD_WORKER corrects their own logs on SCR-WORK-M-01).
// FIELD_WORKER does hold WORK_LOG_VIEW and WORK_LOG_UPDATE (own logs), and no code is specific to "administrator", so - like SCR-PLAN-01 -
// the screens need WORK_LOG_VIEW plus WORK_PLAN_UPDATE (held by FARM_OWNER and FARM_MANAGER, never by FIELD_WORKER); the Sidebar hides the
// entry through meta.permission = WORK_PLAN_UPDATE. A dedicated permission is a change request (RESULT-WO-224). The API stays the final judge.
async function adminGuard(to: Parameters<ReturnType<typeof requirePermission>>[0]) {
  const access = useAccessStore()
  await access.ensureLoaded()
  const ok = access.can('WORK_LOG_VIEW') && access.can('WORK_PLAN_UPDATE')
  return ok ? true : { name: 'forbidden', query: { from: to.fullPath } }
}

const routes: RouteRecordRaw[] = withShell([
  {
    path: '/work-logs',
    name: 'work-log-admin',
    component: () => import('./pages/WorkLogPage.vue'),
    meta: { screenPrefix: 'SCR-WORK', permission: 'WORK_PLAN_UPDATE' },
    beforeEnter: adminGuard,
  },
  {
    path: '/work-logs/:workLogId/history',
    name: 'work-log-history',
    component: () => import('./pages/WorkLogHistoryPage.vue'),
    meta: { screenPrefix: 'SCR-WORK-02', permission: 'WORK_PLAN_UPDATE' },
    beforeEnter: adminGuard,
  },
])

export default routes
