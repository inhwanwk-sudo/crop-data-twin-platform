// @trace FR-AUTH-16 FR-AUTH-18
// GET /role-permissions and GET /role-data-scopes (AUTH_ROLE_GRANT: FARM_OWNER, SYS_ADMIN). Read-only views of the ADR-0041 seed.
// The optional farm_business_id puts the call under account scope; it is sent when the user has an active farm. SYS_ADMIN without
// a farm calls without it (global). Role grant/revoke is not part of this WO (WO-112, PD-32).
import { useAuthStore } from '@/stores/auth'

export interface RolePermission {
  role_code: string
  permission_code: string
}
export interface RoleScope {
  role_code: string
  data_scope_code: string
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function items(body: unknown, what: string): Record<string, unknown>[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error(`Unexpected ${what} response`)
  return body.items.filter(isObj)
}

export async function fetchRolePermissions(farmId: string | null): Promise<RolePermission[]> {
  const body = await useAuthStore().api().get<unknown>('/role-permissions', { query: { farm_business_id: farmId ?? undefined } })
  return items(body, 'role-permissions').map((r) => {
    if (typeof r.role_code !== 'string' || typeof r.permission_code !== 'string') throw new Error('Unexpected role-permissions item')
    return { role_code: r.role_code, permission_code: r.permission_code }
  })
}

export async function fetchRoleScopes(farmId: string | null): Promise<RoleScope[]> {
  const body = await useAuthStore().api().get<unknown>('/role-data-scopes', { query: { farm_business_id: farmId ?? undefined } })
  return items(body, 'role-data-scopes').map((r) => {
    if (typeof r.role_code !== 'string' || typeof r.data_scope_code !== 'string') throw new Error('Unexpected role-data-scopes item')
    return { role_code: r.role_code, data_scope_code: r.data_scope_code }
  })
}
