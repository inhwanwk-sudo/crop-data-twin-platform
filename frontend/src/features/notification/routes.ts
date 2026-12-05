import type { RouteRecordRaw } from 'vue-router'
import { withShell } from '@/shell/layout'

// SCR-NOTIF-01 (알림함, PC+mobile, FR-PLAN-06/FR-RISK-04) and SCR-NOTIF-M-02 (푸시 알림 설정, mobile, ADR-0052/0086; WO-227 builds it
// as the UI of FR-PLAN-06, PD-10 hold lifted). Both show the user's own data only: no Permission code (API spec Core v1.26 s15,
// "본인 것만"), so no meta.permission and no permission guard: every logged-in role may open them (the login guard still applies).
// The Sidebar leaf '알림' (nav_menu screen_prefix SCR-NOTIF) links to SCR-NOTIF-01. SCR-NOTIF-M-02 has its own prefix and is
// reached from the inbox ("알림 설정"); the mobile route convention /m/... (PD-35) applies to it.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/notifications',
    name: 'notifications',
    component: () => import('./pages/NotificationListPage.vue'),
    meta: { screenPrefix: 'SCR-NOTIF' },
  },
  {
    path: '/m/notifications/settings',
    name: 'notification-settings',
    component: () => import('./pages/PushSettingsPage.vue'),
    meta: { screenPrefix: 'SCR-NOTIF-M' },
  },
])

export default routes
