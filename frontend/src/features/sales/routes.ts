import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// DOM-16 sales (PC only, no mobile screen: ADR-0009). The Sidebar leaf '판매 관리' (nav_menu screen_prefix SCR-SALE) opens the list/confirm screen
// SCR-SALE-02; 판매 등록 (SCR-SALE-01) and 채널별 순수익 비교 (SCR-SALE-03) are reached from it (the seed has one sub-menu for the three screens, see RESULT-WO-323).
// FIELD_WORKER, CONSULTANT and SYS_ADMIN hold no SALES permission: no menu entry, a direct URL ends on the forbidden page and nothing is requested.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/sales',
    name: 'sales',
    component: () => import('./pages/SalesListPage.vue'),
    meta: { screenPrefix: 'SCR-SALE', permission: 'SALES_VIEW' },
    beforeEnter: requirePermission('SALES_VIEW'),
  },
  {
    path: '/sales/new',
    name: 'sales-new',
    component: () => import('./pages/SaleRegisterPage.vue'),
    meta: { screenPrefix: 'SCR-SALE-01', permission: 'SALES_CREATE' },
    beforeEnter: requirePermission('SALES_CREATE'),
  },
  {
    path: '/sales/channels',
    name: 'sales-channels',
    component: () => import('./pages/ChannelComparePage.vue'),
    meta: { screenPrefix: 'SCR-SALE-03', permission: 'SALES_VIEW' },
    beforeEnter: requirePermission('SALES_VIEW'),
  },
])

export default routes
