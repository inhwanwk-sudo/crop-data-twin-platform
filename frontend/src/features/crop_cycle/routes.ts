import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-CYCLE-01 (작형 목록, CROP_CYCLE_VIEW) and SCR-CYCLE-02 (작형 등록/상세). FR-CYCLE-01~08.
// The Sidebar leaf '작형 관리' (nav_menu screen_prefix SCR-CYCLE) links to SCR-CYCLE-01. SCR-CYCLE-02 has its own prefix (it is
// reached from the list, from SCR-FIELD-01 ('작형 만들기', `?field_id=`) and after a registration), so it is not a menu leaf.
// `/crop-cycles/new` (static) wins over `/crop-cycles/:cycleId` regardless of order.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/crop-cycles',
    name: 'crop-cycle-list',
    component: () => import('./pages/CycleListPage.vue'),
    meta: { screenPrefix: 'SCR-CYCLE', permission: 'CROP_CYCLE_VIEW' },
    beforeEnter: requirePermission('CROP_CYCLE_VIEW'),
  },
  {
    path: '/crop-cycles/new',
    name: 'crop-cycle-new',
    component: () => import('./pages/CycleCreatePage.vue'),
    meta: { screenPrefix: 'SCR-CYCLE-02', permission: 'CROP_CYCLE_CREATE' },
    beforeEnter: requirePermission('CROP_CYCLE_CREATE'),
  },
  {
    path: '/crop-cycles/:cycleId',
    name: 'crop-cycle-detail',
    component: () => import('./pages/CycleDetailPage.vue'),
    meta: { screenPrefix: 'SCR-CYCLE-02', permission: 'CROP_CYCLE_VIEW' },
    beforeEnter: requirePermission('CROP_CYCLE_VIEW'),
  },
])

export default routes
