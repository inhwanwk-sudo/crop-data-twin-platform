import type { NavigationGuard, RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'
import { useAccessStore } from '@/shell/access'

// SCR-ACCOUNT-03 사용자 초대 관리 (PC, ACCOUNT_INVITE) and SCR-ACCOUNT-04 초대 수락·거절 (FR-AUTH-11, FR-AUTH-24).
//  - /account/invitations              SCR-ACCOUNT-03, inside the shell. The Sidebar entry comes from a nav_menu row with
//                                      screen_prefix 'SCR-ACCOUNT-03' (data, ADR-0144; the DDL 18 seed has none yet).
//  - /account/invitations/supervision  SCR-ACCOUNT-04 PC: SYS_ADMIN supervision, read-only (ADR-0117). Gated by ROLE, not by a
//                                      permission code (the spec names none). Deliberately NO screenPrefix: a Sidebar row would
//                                      otherwise show it to every role.
//  - /invitations/:invitationId        SCR-ACCOUNT-04 accept/decline (PC and phone, same page; SCR-ACCOUNT-04-M is not built, PD-10).
//                                      OUTSIDE the shell on purpose: the invitee usually has no farm yet, and the shell then shows
//                                      only "no affiliation". Login-protected by the router guard (login redirect returns here).
const requireSysAdmin: NavigationGuard = async (to) => {
  const access = useAccessStore()
  await access.ensureLoaded()
  return access.isPlatformAdmin ? true : { name: 'forbidden', query: { from: to.fullPath } }
}

const routes: RouteRecordRaw[] = [
  ...withShell([
    {
      path: '/account/invitations',
      name: 'invitation-manage',
      component: () => import('./pages/InvitationManagePage.vue'),
      meta: { screenPrefix: 'SCR-ACCOUNT-03', permission: 'ACCOUNT_INVITE' },
      beforeEnter: requirePermission('ACCOUNT_INVITE'),
    },
    {
      path: '/account/invitations/supervision',
      name: 'invitation-supervise',
      component: () => import('./pages/InvitationSupervisePage.vue'),
      beforeEnter: requireSysAdmin,
    },
  ]),
  {
    path: '/invitations/:invitationId',
    name: 'invitation-respond',
    component: () => import('./pages/InvitationRespondPage.vue'),
  },
]

export default routes
