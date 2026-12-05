import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// DOM-14 quality (PC only, no mobile screen, no offline: spec "PC 미지원"). The Sidebar leaf '품질 관리' (nav_menu screen_prefix SCR-QUAL) opens 품질검사 등록·현황·정정 (SCR-QUAL-01);
// 품질등급 변경 요청·승인 (SCR-QUAL-02) is reached from it ('등급 변경 요청') and by its own address (the seed has one sub-menu for the two screens, same as SCR-SETTLE). Both need QUALITY_VIEW
// (FARM_OWNER, FARM_MANAGER, SALES_MANAGER, CONSULTANT hold it): ACCOUNT_MANAGER, FIELD_WORKER and SYS_ADMIN get no menu entry and a direct URL ends on the forbidden page with nothing requested.
// The actions inside check QUALITY_CREATE / QUALITY_APPROVE. FR-QUAL-01..06.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/quality',
    name: 'quality',
    component: () => import('./pages/QualityPage.vue'),
    meta: { screenPrefix: 'SCR-QUAL', permission: 'QUALITY_VIEW' },
    beforeEnter: requirePermission('QUALITY_VIEW'),
  },
  {
    path: '/quality/grade-changes',
    name: 'quality-grade-changes',
    component: () => import('./pages/GradeChangePage.vue'),
    meta: { screenPrefix: 'SCR-QUAL-02', permission: 'QUALITY_VIEW' },
    beforeEnter: requirePermission('QUALITY_VIEW'),
  },
])

export default routes
