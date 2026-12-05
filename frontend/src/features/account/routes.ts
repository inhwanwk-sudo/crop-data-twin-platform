import type { RouteRecordRaw } from 'vue-router'
import { withShell } from '@/shell/layout'
import { anonymousOnly, requireSysAdmin } from './guards'

// SCR-ACCOUNT-05 (사용자 회원가입): public, outside the shell, for people who are not logged in (a logged-in user is sent home).
// SCR-ACCOUNT-06 (사용자 계정 관리): inside the shell, SYS_ADMIN only (role gate, no Permission code). No nav_menu seed row exists
// for it ('관리 > 사용자·권한 > 사용자 계정', screen spec): it is opened from SCR-AUTHROLE-01 and gets a Sidebar entry when an
// administrator adds a nav_menu row with the screen prefix below (SCR-MENU-01).
// Other SCR-ACCOUNT-* screens (01 farm account, 03/04 invitations) belong to other WOs and register their own routes.
const routes: RouteRecordRaw[] = [
  {
    path: '/signup',
    name: 'signup',
    component: () => import('./pages/SignupPage.vue'),
    meta: { public: true },
    beforeEnter: anonymousOnly,
  },
  ...withShell([
    {
      path: '/admin/users',
      name: 'admin-users',
      component: () => import('./pages/UserAccountPage.vue'),
      meta: { screenPrefix: 'SCR-ACCOUNT-06' },
      beforeEnter: requireSysAdmin,
    },
  ]),
]

export default routes
