// @trace FR-MENU-01
import type { RouteRecordRaw } from 'vue-router'

/**
 * Wraps feature routes in the application shell (header + Sidebar). A feature's routes.ts calls
 * `withShell([...])`; `router.ts` and `App.vue` stay untouched (routes auto-register, WO-008).
 * Child paths must be absolute (`/settings/menu`).
 */
// One loader for every feature: all shell parents render the same component, so moving between features keeps the shell
// (and its open Sidebar groups) instead of remounting it.
const loadShell = () => import('./AppShell.vue')

export function withShell(children: RouteRecordRaw[]): RouteRecordRaw[] {
  return [{ path: '/_shell', component: loadShell, children }]
}
