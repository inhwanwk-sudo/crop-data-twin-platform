import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-AUTHROLE-01 (역할/권한 관리, PC). FR-AUTH-16·18. AUTH_ROLE_GRANT = FARM_OWNER, SYS_ADMIN (Permission map v1.12).
// nav_menu seed row: 기준정보관리 > 사용자·권한 (screen prefix SCR-AUTHROLE).
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/authority/roles',
    name: 'authority-roles',
    component: () => import('./pages/RolePermissionPage.vue'),
    meta: { screenPrefix: 'SCR-AUTHROLE', permission: 'AUTH_ROLE_GRANT' },
    beforeEnter: requirePermission('AUTH_ROLE_GRANT'),
  },
])

export default routes
