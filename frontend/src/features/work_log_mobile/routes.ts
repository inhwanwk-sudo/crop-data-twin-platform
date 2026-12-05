import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'
import { startOutboxAutoSync } from '@/offline/autostart'

// SCR-WORK-M-01 (작업일지 빠른입력, /m/work/new[?plan_id=|?draft=]) and SCR-WORK-M-02 (동기화 충돌 확인, /m/work/conflicts), FR-WORK-01~05.
// PD-35 mobile route convention /m/...; neither is a Sidebar leaf (nav_menu has SCR-WORK for the PC list), hence their own prefixes.
// Importing this file also arms the outbox auto-sync (online / app resumed / every 60 s / after login): routes are loaded at start-up.
startOutboxAutoSync()

const routes: RouteRecordRaw[] = withShell([
  {
    path: '/m/work/new',
    name: 'work-log-mobile-new',
    component: () => import('./pages/WorkLogQuickPage.vue'),
    meta: { screenPrefix: 'SCR-WORK-M-01', permission: 'WORK_LOG_CREATE' },
    beforeEnter: requirePermission('WORK_LOG_CREATE'),
  },
  {
    path: '/m/work/conflicts',
    name: 'work-log-mobile-conflicts',
    component: () => import('./pages/SyncConflictsPage.vue'),
    meta: { screenPrefix: 'SCR-WORK-M-02', permission: 'WORK_LOG_CREATE' },
    beforeEnter: requirePermission('WORK_LOG_CREATE'),
  },
  // 정정 모드 (QA-D-058, ADR-0177 item 4; the two routes are a WO-231 assumption): a FIELD_WORKER corrects his own log, online only.
  {
    path: '/m/work/mine',
    name: 'work-log-mobile-mine',
    component: () => import('./pages/MyWorkLogsPage.vue'),
    meta: { screenPrefix: 'SCR-WORK-M-01', permission: 'WORK_LOG_UPDATE' },
    beforeEnter: requirePermission('WORK_LOG_UPDATE'),
  },
  {
    path: '/m/work/:workLogId/edit',
    name: 'work-log-mobile-edit',
    component: () => import('./pages/WorkLogCorrectionPage.vue'),
    meta: { screenPrefix: 'SCR-WORK-M-01', permission: 'WORK_LOG_UPDATE' },
    beforeEnter: requirePermission('WORK_LOG_UPDATE'),
  },
])

export default routes
