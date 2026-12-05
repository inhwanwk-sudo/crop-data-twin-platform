import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-FIELD-01 (필지 목록/등록/수정, FIELD_VIEW) and SCR-FIELD-02 (필지 임대차 계약 관리, FIELD_LEASE_MANAGE).
// FR-FIELD-01~05. The Sidebar leaf '필지 관리' (nav_menu screen_prefix SCR-FIELD) links to SCR-FIELD-01; SCR-FIELD-02 is
// reached from the detail panel of a leased field (screen spec: 진입점) and has its own prefix, so it is not a menu leaf.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/fields',
    name: 'field-list',
    component: () => import('./pages/FieldListPage.vue'),
    meta: { screenPrefix: 'SCR-FIELD', permission: 'FIELD_VIEW' },
    beforeEnter: requirePermission('FIELD_VIEW'),
  },
  {
    path: '/fields/:fieldId/leases',
    name: 'field-leases',
    component: () => import('./pages/FieldLeasePage.vue'),
    meta: { screenPrefix: 'SCR-FIELD-02', permission: 'FIELD_LEASE_MANAGE' },
    beforeEnter: requirePermission('FIELD_LEASE_MANAGE'),
  },
])

export default routes
