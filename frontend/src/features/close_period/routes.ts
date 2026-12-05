import type { NavigationGuard, RouteRecordRaw } from 'vue-router'
import { useAccessStore } from '@/shell/access'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// DOM-19 close period (PC only, no mobile screen: ADR-0009, spec item 11). The Sidebar leaf '마감 관리' (nav_menu screen_prefix SCR-CLOSE) opens
// SCR-CLOSE-01 (월마감/시즌마감); SCR-CLOSE-02 (재오픈 요청/승인) is reached from it and from the closed-period guidance of other screens
// (components/CloseGuidance.vue, link `/close/reopen?month=YYYY-MM` or `?crop_cycle_id=`).
// Route permissions: SCR-CLOSE-01 needs CLOSE_PERIOD_REOPEN_REQUEST (FARM_OWNER, FARM_MANAGER): the one code every role that works on this screen
// holds (execute buttons need CLOSE_PERIOD_CLOSE = FARM_OWNER and are hidden for the others). SCR-CLOSE-02 also opens for CLOSE_PERIOD_REOPEN
// (SYS_ADMIN, ADR-0109 approval path). FIELD_WORKER, SALES_MANAGER, ACCOUNT_MANAGER and CONSULTANT hold none: no menu entry, a direct URL ends on
// the forbidden page and nothing is requested.
const requireAnyClose: NavigationGuard = async (to) => {
  const access = useAccessStore()
  await access.ensureLoaded()
  if (access.can('CLOSE_PERIOD_REOPEN_REQUEST') || access.can('CLOSE_PERIOD_REOPEN')) return true
  return { name: 'forbidden', query: { from: to.fullPath } }
}

const routes: RouteRecordRaw[] = withShell([
  {
    path: '/close',
    name: 'close-period',
    component: () => import('./pages/ClosePage.vue'),
    meta: { screenPrefix: 'SCR-CLOSE', permission: 'CLOSE_PERIOD_REOPEN_REQUEST' },
    beforeEnter: requirePermission('CLOSE_PERIOD_REOPEN_REQUEST'),
  },
  {
    path: '/close/reopen',
    name: 'close-reopen',
    component: () => import('./pages/ReopenPage.vue'),
    meta: { screenPrefix: 'SCR-CLOSE-02' },
    beforeEnter: requireAnyClose,
  },
])

export default routes
