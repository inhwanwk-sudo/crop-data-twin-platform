import type { NavigationGuard, RouteRecordRaw } from 'vue-router'
import { withShell } from '@/shell/layout'
import { useAccessStore } from '@/shell/access'

// SCR-ACCOUNT-01 영농경영계정 관리 (PC, FR-AUTH-06/07/08/09/10/14/15/17/23; the role grant of SCR-AUTHROLE-01 lives in its detail panel).
//  - /account/farm-businesses      inside the shell. screenPrefix 'SCR-ACCOUNT' = the nav_menu row 계정/권한 관리 (DDL 12 seed, ADR-0144).
//                                  Entry: ACCOUNT_MANAGE (FARM_OWNER, ACCOUNT_MANAGER). The platform SYS_ADMIN holds no ACCOUNT_MANAGE seed
//                                  but views every account read-only (ADR-0117, PD-31): gated by ROLE here (primary_role_code from /auth/me, ADR-0171), the API judges.
//  - /account/farm-businesses/new  the registration form on its own page OUTSIDE the shell: a user without any affiliation (the very first
//                                  account, FR-AUTH-23) only gets the 'no affiliation' notice inside the shell. Entry: no affiliation at all, or
//                                  ACCOUNT_CREATE (the READ_ONLY CONSULTANT is refused by the API too, PD-26).
const requireAccounts: NavigationGuard = async (to) => {
  const access = useAccessStore()
  await access.ensureLoaded()
  if (access.status === 'ready' && (access.can('ACCOUNT_MANAGE') || access.isPlatformAdmin)) return true
  return { name: 'forbidden', query: { from: to.fullPath } }
}
const requireCreate: NavigationGuard = async (to) => {
  const access = useAccessStore()
  await access.ensureLoaded()
  if (access.status === 'ready' && (!access.hasMembership || access.me?.memberships.some((m) => m.permissions.includes('ACCOUNT_CREATE')))) return true
  return { name: 'forbidden', query: { from: to.fullPath } }
}

const routes: RouteRecordRaw[] = [
  ...withShell([
    {
      path: '/account/farm-businesses',
      name: 'farm-business-manage',
      component: () => import('./pages/AccountPage.vue'),
      // meta.permission hides the Sidebar entry from every role without ACCOUNT_MANAGE; the guard above also lets the SYS_ADMIN in by URL.
      meta: { screenPrefix: 'SCR-ACCOUNT', permission: 'ACCOUNT_MANAGE' },
      beforeEnter: requireAccounts,
    },
  ]),
  {
    path: '/account/farm-businesses/new',
    name: 'farm-business-new',
    component: () => import('./pages/AccountCreatePage.vue'),
    beforeEnter: requireCreate,
  },
]

export default routes
