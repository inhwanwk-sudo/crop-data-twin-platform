import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// DOM-15 storage. SCR-STORE-01 저장 로트 목록·입고·손실 현황 (PC, /storage; the Sidebar leaf '저장 관리', nav_menu screen_prefix SCR-STORE) needs STORAGE_VIEW; SCR-STORE-02 로트 상세·재고 사건·이동
// (PC, /storage/lots/:lotId, reached from a lot row) needs STORAGE_VIEW; SCR-STORE-03 폐기 승인 (PC, /storage/disposals; linked from SCR-STORE-01 and SCR-STORE-02, the seed has one
// sub-menu for the storage screens) needs STORAGE_APPROVE; SCR-STORE-M-01 폐기 등록 (mobile, /m/storage/disposal/new) needs STORAGE_CREATE. FR-STORE-01, 02, 03, 04. Permission =
// Permission seed (DDL 18): STORAGE_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER, CONSULTANT; STORAGE_CREATE = FARM_OWNER, FARM_MANAGER, FIELD_WORKER; STORAGE_APPROVE = FARM_OWNER,
// FARM_MANAGER. SALES_MANAGER, ACCOUNT_MANAGER and SYS_ADMIN hold none: no menu entry, a direct URL ends on the forbidden page and nothing is requested.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/storage',
    name: 'storage',
    component: () => import('./pages/StoragePage.vue'),
    meta: { screenPrefix: 'SCR-STORE', permission: 'STORAGE_VIEW' },
    beforeEnter: requirePermission('STORAGE_VIEW'),
  },
  {
    path: '/storage/lots/:lotId',
    name: 'storage-lot',
    component: () => import('./pages/LotDetailPage.vue'),
    meta: { screenPrefix: 'SCR-STORE-02', permission: 'STORAGE_VIEW' },
    beforeEnter: requirePermission('STORAGE_VIEW'),
  },
  {
    path: '/storage/disposals',
    name: 'storage-disposals',
    component: () => import('./pages/DisposalApprovalPage.vue'),
    meta: { screenPrefix: 'SCR-STORE-03', permission: 'STORAGE_APPROVE' },
    beforeEnter: requirePermission('STORAGE_APPROVE'),
  },
  {
    path: '/m/storage/disposal/new',
    name: 'storage-disposal-mobile',
    component: () => import('./pages/DisposalQuickPage.vue'),
    meta: { screenPrefix: 'SCR-STORE-M-01', permission: 'STORAGE_CREATE' },
    beforeEnter: requirePermission('STORAGE_CREATE'),
  },
])

export default routes
