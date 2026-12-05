// @trace FR-MENU-01 FR-AUTH-04
import type { NavigationGuard } from 'vue-router'
import { useAccessStore } from './access'

declare module 'vue-router' {
  interface RouteMeta {
    /** Prefix of the screen this route implements (`SCR-MENU`): the Sidebar links nav_menu rows to routes by it. */
    screenPrefix?: string
    /** Permission code the screen needs; without it the Sidebar hides the entry and direct URL entry is blocked. */
    permission?: string
  }
}

/**
 * Direct URL entry check against GET /auth/me (the API still enforces; this is the UI layer of defense in depth,
 * ADR-0031/0041). No affiliation, a failed /auth/me and a missing permission all end on the forbidden screen.
 */
export function requirePermission(code: string): NavigationGuard {
  return async (to) => {
    const access = useAccessStore()
    await access.ensureLoaded()
    if (access.can(code)) return true
    return { name: 'forbidden', query: { from: to.fullPath } }
  }
}
