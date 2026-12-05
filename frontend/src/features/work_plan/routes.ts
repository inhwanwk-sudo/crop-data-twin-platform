import type { RouteRecordRaw } from 'vue-router'
import { useAccessStore } from '@/shell/access'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-PLAN-01 (작업계획 목록/캘린더) and SCR-PLAN-02 (등록/수정/재할당), FR-PLAN-01~05. The Sidebar leaf '영농계획'
// (nav_menu screen_prefix SCR-PLAN) links to SCR-PLAN-01; SCR-PLAN-02 has its own prefix and is reached from the list.
// Both screens are for plan managers: the spec says FIELD_WORKER has no access (등록부 CG-04, plans are read on SCR-HOME-M-01),
// but FIELD_WORKER holds WORK_PLAN_VIEW (own plans). So SCR-PLAN-01 needs WORK_PLAN_VIEW plus at least one management
// permission; the Sidebar hides the entry through meta.permission = WORK_PLAN_CREATE (FIELD_WORKER lacks it).
async function planManagerGuard(to: Parameters<ReturnType<typeof requirePermission>>[0]) {
  const access = useAccessStore()
  await access.ensureLoaded()
  const ok = access.can('WORK_PLAN_VIEW') && (access.can('WORK_PLAN_CREATE') || access.can('WORK_PLAN_UPDATE') || access.can('WORK_PLAN_REASSIGN'))
  return ok ? true : { name: 'forbidden', query: { from: to.fullPath } }
}

const routes: RouteRecordRaw[] = withShell([
  {
    path: '/work-plans',
    name: 'work-plan-list',
    component: () => import('./pages/WorkPlanListPage.vue'),
    meta: { screenPrefix: 'SCR-PLAN', permission: 'WORK_PLAN_CREATE' },
    beforeEnter: planManagerGuard,
  },
  {
    path: '/work-plans/new',
    name: 'work-plan-new',
    component: () => import('./pages/WorkPlanFormPage.vue'),
    props: { mode: 'register' },
    meta: { screenPrefix: 'SCR-PLAN-02', permission: 'WORK_PLAN_CREATE' },
    beforeEnter: requirePermission('WORK_PLAN_CREATE'),
  },
  {
    path: '/work-plans/:planId/edit',
    name: 'work-plan-edit',
    component: () => import('./pages/WorkPlanFormPage.vue'),
    props: { mode: 'edit' },
    meta: { screenPrefix: 'SCR-PLAN-02', permission: 'WORK_PLAN_UPDATE' },
    beforeEnter: requirePermission('WORK_PLAN_UPDATE'),
  },
  {
    path: '/work-plans/:planId/reassign',
    name: 'work-plan-reassign',
    component: () => import('./pages/WorkPlanFormPage.vue'),
    props: { mode: 'reassign' },
    meta: { screenPrefix: 'SCR-PLAN-02', permission: 'WORK_PLAN_REASSIGN' },
    beforeEnter: requirePermission('WORK_PLAN_REASSIGN'),
  },
])

export default routes
