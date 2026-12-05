import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-MENU-01 (메뉴 관리, 설정). FR-MENU-01. NAV_MENU_MANAGE = FARM_OWNER, SYS_ADMIN (Permission map v1.12).
// The shell's 'forbidden' page lives here because routes only register from features/*/routes.ts (WO-008 rule).
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/settings/menu',
    name: 'menu-manage',
    component: () => import('./pages/MenuManagePage.vue'),
    meta: { screenPrefix: 'SCR-MENU', permission: 'NAV_MENU_MANAGE' },
    beforeEnter: requirePermission('NAV_MENU_MANAGE'),
  },
  {
    path: '/forbidden',
    name: 'forbidden',
    component: () => import('@/shell/ForbiddenPage.vue'),
  },
])

export default routes
