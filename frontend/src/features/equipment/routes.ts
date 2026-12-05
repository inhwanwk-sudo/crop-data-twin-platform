import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-EQUIP-01 장비 사용이력·비용 현황 (PC, DOM-08), FR-EQUIP-01/02/05/06/07. Sidebar leaf '장비 관리' (screen_prefix SCR-EQUIP).
// Needs EQUIPMENT_VIEW (FARM_OWNER, FARM_MANAGER, ACCOUNT_MANAGER); FIELD_WORKER has no access to this screen.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/equipment',
    name: 'equipment',
    component: () => import('./pages/EquipmentPage.vue'),
    meta: { screenPrefix: 'SCR-EQUIP', permission: 'EQUIPMENT_VIEW' },
    beforeEnter: requirePermission('EQUIPMENT_VIEW'),
  },
])

export default routes
