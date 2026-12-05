import type { RouteRecordRaw } from 'vue-router'
import { useAccessStore } from '@/shell/access'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-HOME inside the application shell (header + Sidebar), so a login lands on a page with the menu (WO-010b).
// '/' is the post-login landing: a user who holds PROFIT_VIEW or WORK_LOG_VIEW goes on to the role-specific PC home /dashboard (SCR-HOME-PC-01; the money
// widgets or, for FIELD_WORKER / CONSULTANT, the money-free GET /dashboard/worker view - STATE memo 99). Users with neither (SYS_ADMIN without a farm role,
// no affiliation) stay on the placeholder page, which explains where to go.
// SCR-HOME-M-01 (모바일 홈/오늘 할 일, FR-PLAN-04/06, WORK-01) is owned by WO-222 (PD-35) and lives under the mobile route
// convention /m/... : /m/home. It is not a Sidebar leaf (nav_menu has SCR-HOME only), hence its own screen prefix.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/',
    name: 'home',
    component: () => import('./pages/HomePlaceholder.vue'),
    meta: { screenPrefix: 'SCR-HOME' },
    beforeEnter: async () => {
      const access = useAccessStore()
      await access.ensureLoaded()
      if (access.can('PROFIT_VIEW') || access.can('WORK_LOG_VIEW')) return { path: '/dashboard', replace: true }
      return true
    },
  },
  {
    path: '/m/home',
    name: 'home-mobile',
    component: () => import('./pages/MobileHomePage.vue'),
    meta: { screenPrefix: 'SCR-HOME-M', permission: 'WORK_PLAN_VIEW' },
    beforeEnter: requirePermission('WORK_PLAN_VIEW'),
  },
])

export default routes
