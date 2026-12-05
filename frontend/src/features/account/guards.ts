// @trace FR-AUTH-29 FR-AUTH-28
import type { NavigationGuard } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useAccessStore } from '@/shell/access'

/**
 * SCR-ACCOUNT-06 is gated by the role itself, no Permission code (screen spec, PD-31): the platform SYS_ADMIN (/auth/me
 * primary_role_code, ADR-0171; membership not needed) opens it (the global call names no farm). UI layer of defense in depth: GET /users checks the role again.
 */
export const requireSysAdmin: NavigationGuard = async (to) => {
  const access = useAccessStore()
  await access.ensureLoaded()
  return access.isPlatformAdmin ? true : { name: 'forbidden', query: { from: to.fullPath } }
}

/**
 * Global SYS_ADMIN actions are not tied to a farm: held when the code is global (ADR-0171) or any membership holds it. The temporary
 * password (ACCOUNT_PASSWORD_RESET) is not in global_permissions, but ADR-0171 #2 lets the platform SYS_ADMIN issue it without any
 * membership, so that one is the role itself.
 */
export function holdsAnywhere(code: string): boolean {
  const access = useAccessStore()
  if (access.status !== 'ready') return false
  if (access.can(code)) return true
  if (code === 'ACCOUNT_PASSWORD_RESET' && access.isPlatformAdmin) return true
  return (access.me?.memberships ?? []).some((m) => m.permissions.includes(code))
}

/** SCR-ACCOUNT-05 is for people who are not logged in: a logged-in user is sent home. */
export const anonymousOnly: NavigationGuard = () => (useAuthStore().isAuthenticated ? { path: '/' } : true)
