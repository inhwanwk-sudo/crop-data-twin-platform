import { createRouter, type RouteRecordRaw, type RouterHistory, type Router } from 'vue-router'

type RouteModules = Record<string, { default: unknown }>

declare module 'vue-router' {
  interface RouteMeta {
    /** true: reachable without a session (login, signup, ...). Everything else requires login. */
    public?: boolean
  }
}

/**
 * Feature routes auto-register: every `src/features/<name>/routes.ts` default-exports RouteRecordRaw[].
 * Later WOs add a feature folder; they never edit this file.
 */
export function collectRoutes(
  modules: RouteModules = import.meta.glob('../features/*/routes.ts', { eager: true }) as RouteModules,
): RouteRecordRaw[] {
  const out: RouteRecordRaw[] = []
  for (const key of Object.keys(modules).sort()) {
    const routes = modules[key].default
    if (!Array.isArray(routes)) throw new Error(`${key}: routes.ts must default-export a RouteRecordRaw[] (features/<name>/routes.ts)`)
    out.push(...(routes as RouteRecordRaw[]))
  }
  return out
}

/** Only same-origin absolute paths may be used as a post-login target. */
export function safeRedirect(target: unknown): string {
  if (typeof target !== 'string') return '/'
  if (!target.startsWith('/') || target.startsWith('//') || target.startsWith('/\\')) return '/'
  return target
}

export interface AuthState {
  isAuthenticated: boolean
  /** Temporary-password session (ADR-0165): every route except the password change screen is closed. */
  mustChangePassword?: boolean
}

export function createAppRouter(history: RouterHistory, routes: RouteRecordRaw[], auth: AuthState): Router {
  const router = createRouter({ history, routes })
  router.beforeEach((to) => {
    // WO-111: after a temporary-password login only the change screen is reachable (the API answers 403 PASSWORD_CHANGE_REQUIRED
    // everywhere else, so no other screen could load anyway).
    if (auth.isAuthenticated && auth.mustChangePassword === true && to.name !== 'password-change') return { name: 'password-change' }
    if (to.meta.public) {
      if (to.name === 'login' && auth.isAuthenticated) return '/'
      return true
    }
    if (!auth.isAuthenticated) return { name: 'login', query: { redirect: to.fullPath } }
    return true
  })
  return router
}
