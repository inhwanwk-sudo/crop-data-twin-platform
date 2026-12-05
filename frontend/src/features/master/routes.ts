import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-MASTER-01..04 (기준정보, PC admin). FR-MASTER-01~10. Reading needs CODE_MASTER_VIEW (all roles, ADR-0166/0167), data
// sources DATA_SOURCE_VIEW (not FIELD_WORKER). Writing is decided on the screens by CODE_MASTER_MANAGE / DATA_SOURCE_MANAGE.
// nav_menu has one entry for the group (screen prefix SCR-MASTER = the code screen); the other screens are linked from the
// 기준정보 link bar on each screen, and from the Sidebar if an admin adds nav_menu rows with the prefixes below (SCR-MENU-01).
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/master/codes',
    name: 'master-codes',
    component: () => import('./pages/CodeManagePage.vue'),
    meta: { screenPrefix: 'SCR-MASTER', permission: 'CODE_MASTER_VIEW' },
    beforeEnter: requirePermission('CODE_MASTER_VIEW'),
  },
  {
    path: '/master/crops',
    name: 'master-crops',
    component: () => import('./pages/CropVarietyPage.vue'),
    meta: { screenPrefix: 'SCR-MASTER-02', permission: 'CODE_MASTER_VIEW' },
    beforeEnter: requirePermission('CODE_MASTER_VIEW'),
  },
  {
    path: '/master/work-codes',
    name: 'master-work-codes',
    component: () => import('./pages/WorkCodePage.vue'),
    meta: { screenPrefix: 'SCR-MASTER-03', permission: 'CODE_MASTER_VIEW' },
    beforeEnter: requirePermission('CODE_MASTER_VIEW'),
  },
  {
    path: '/master/data-sources',
    name: 'master-data-sources',
    component: () => import('./pages/DataSourcePage.vue'),
    meta: { screenPrefix: 'SCR-MASTER-04', permission: 'DATA_SOURCE_VIEW' },
    beforeEnter: requirePermission('DATA_SOURCE_VIEW'),
  },
])

export default routes
