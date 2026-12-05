import type { RouteRecordRaw } from 'vue-router'
import { useAccessStore } from '@/shell/access'
import { withShell } from '@/shell/layout'

// SCR-HOME-PC-01 (관리자 홈 대시보드, PC, 공통). It is the role-specific first screen after login (reached from the home page '/', which WO-222 owns and
// which keeps its heading): PROFIT_VIEW holders (FARM_OWNER, FARM_MANAGER, SALES_MANAGER, ACCOUNT_MANAGER) get the role-shaped aggregate of GET /dashboard/metrics;
// everyone else who may read work logs (FIELD_WORKER, CONSULTANT) gets the money-free GET /dashboard/worker view; SYS_ADMIN holds neither and ends on the
// forbidden page. The screen has no Sidebar leaf of its own (nav_menu has SCR-HOME only), hence its own screen prefix.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/dashboard',
    name: 'dashboard',
    component: () => import('./pages/HomeDashboardPage.vue'),
    meta: { screenPrefix: 'SCR-HOME-PC' },
    beforeEnter: async (to) => {
      const access = useAccessStore()
      await access.ensureLoaded()
      if (access.can('PROFIT_VIEW') || access.can('WORK_LOG_VIEW')) return true
      return { name: 'forbidden', query: { from: to.fullPath } }
    },
  },
])

export default routes
