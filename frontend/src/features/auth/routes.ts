import type { RouteRecordRaw } from 'vue-router'

// SCR-COMMON-01 (login), and the forced password change after a temporary-password login (ADR-0165, outside the shell).
// The sign-up route (/signup, SCR-ACCOUNT-05) lives in features/account/routes.ts.
// /password-change is NOT public: it needs the (temporary-password) session; the router guard (router.ts) confines a
// must_change_password session to it.
const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('./pages/LoginPage.vue'),
    meta: { public: true },
  },
  {
    path: '/password-change',
    name: 'password-change',
    component: () => import('./pages/PasswordChangePage.vue'),
  },
  // The other W1 screens (invitation, farm account) send a 403 PASSWORD_CHANGE_REQUIRED user to '/auth/password/change'
  // (the API path); keep that address working.
  { path: '/auth/password/change', redirect: { name: 'password-change' } },
]

export default routes
