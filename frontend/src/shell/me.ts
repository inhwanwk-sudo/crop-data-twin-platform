// @trace FR-AUTH-13 FR-AUTH-04
// GET /auth/me response (ADR-0162, API spec Core v1.26 section 14). Parsed strictly: a body that does not match is an
// error (fail-closed), never "no affiliation".

export interface MeUser {
  app_user_id: string
  user_id: string
  display_name: string
  status: string
  /** ADR-0170 #3: display aid for screen entry only (never a permission decision); null/absent = unknown. */
  primary_role_code: string | null
}

/** One (farm, role) entry; a user with two roles in one farm has two entries (permissions are never merged server-side). */
export interface Membership {
  farm_business_id: string
  farm_name: string
  /** ADR-0179 decision 2: account type of the farm (read only; display aid for pre-disabling buttons, never a permission decision). null = absent/unknown. */
  business_type: string | null
  role_code: string
  data_scope: string
  permissions: string[]
}

export interface Me {
  user: MeUser
  memberships: Membership[]
  /** ADR-0171 #1: farm-independent permission codes of the platform SYS_ADMIN (server-computed); [] for everybody else. */
  global_permissions: string[]
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const str = (v: unknown, what: string): string => {
  if (typeof v !== 'string') throw new Error(`/auth/me: ${what} must be a string`)
  return v
}

export function parseMe(body: unknown): Me {
  if (!isObj(body) || !isObj(body.user) || !Array.isArray(body.memberships)) throw new Error('/auth/me: unexpected body')
  const u = body.user
  const user: MeUser = {
    app_user_id: str(u.app_user_id, 'user.app_user_id'),
    user_id: str(u.user_id, 'user.user_id'),
    display_name: str(u.display_name, 'user.display_name'),
    status: str(u.status, 'user.status'),
    primary_role_code: typeof u.primary_role_code === 'string' ? u.primary_role_code : null,
  }
  const memberships = body.memberships.map((m): Membership => {
    if (!isObj(m) || !Array.isArray(m.permissions)) throw new Error('/auth/me: bad membership')
    return {
      farm_business_id: str(m.farm_business_id, 'farm_business_id'),
      farm_name: str(m.farm_name, 'farm_name'),
      business_type: m.business_type === undefined || m.business_type === null ? null : str(m.business_type, 'business_type'),
      role_code: str(m.role_code, 'role_code'),
      data_scope: str(m.data_scope, 'data_scope'),
      permissions: m.permissions.map((p) => str(p, 'permission')),
    }
  })
  // Absent = [] (fail-closed); present but malformed = error.
  const g = body.global_permissions
  if (g !== undefined && (!Array.isArray(g) || g.some((x) => typeof x !== 'string'))) throw new Error('/auth/me: global_permissions must be a string array')
  return { user, memberships, global_permissions: (g as string[] | undefined) ?? [] }
}
