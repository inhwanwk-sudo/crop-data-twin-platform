// @trace FR-AUTH-17 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-14 FR-AUTH-01
// Bodies of the farm-business API (API spec Core v1.26 section 14; backend WO-104/105). Parsed at the boundary: a body of an
// unexpected shape throws instead of rendering a half-filled screen. Field names are the API names.
// The external identifier never comes back unmasked (ADR-0020): only `external_id_value_masked` exists here.

export type VerificationStatus = 'PENDING' | 'APPROVED' | 'REJECTED'

export interface Representative {
  user_id: string | null
  username: string | null
  phone_number: string | null
}

export interface FarmBusiness {
  farm_business_id: string
  business_name: string
  business_type: string
  is_active: boolean
  labor_hours_per_day: number | null
  representative: Representative
  /** Status of the latest verification (derived by the server), null = none yet. */
  verification_status: VerificationStatus | null
  created_at: string
  updated_at: string
}

export interface Verification {
  verification_id: string
  farm_business_id: string
  verification_type: string
  external_id_value_masked: string | null
  verification_status: VerificationStatus
}

export interface ExternalIdLookup {
  app_user_id: string
  user_id: string
  items: Verification[]
}

export interface RoleRow {
  user_farm_role_id: string
  farm_business_id: string
  app_user_id: string
  role_code: string
  granted_at: string
  revoked_at: string | null
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
function obj(v: unknown, what: string): Record<string, unknown> {
  if (!isObj(v)) throw new Error(`Unexpected ${what}`)
  return v
}
function str(r: Record<string, unknown>, k: string, what: string): string {
  const v = r[k]
  if (typeof v !== 'string') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
const strOrNull = (r: Record<string, unknown>, k: string): string | null => (typeof r[k] === 'string' ? (r[k] as string) : null)

function status(v: unknown, what: string): VerificationStatus | null {
  if (v === null || v === undefined) return null
  if (v === 'PENDING' || v === 'APPROVED' || v === 'REJECTED') return v
  throw new Error(`Unexpected ${what}.verification_status`)
}

export function parseFarm(body: unknown): FarmBusiness {
  const r = obj(body, 'farm business')
  const rep = isObj(r.representative) ? r.representative : {}
  return {
    farm_business_id: str(r, 'farm_business_id', 'farm business'),
    business_name: str(r, 'business_name', 'farm business'),
    business_type: str(r, 'business_type', 'farm business'),
    is_active: r.is_active !== false,
    labor_hours_per_day: typeof r.labor_hours_per_day === 'number' ? r.labor_hours_per_day : null,
    representative: { user_id: strOrNull(rep, 'user_id'), username: strOrNull(rep, 'username'), phone_number: strOrNull(rep, 'phone_number') },
    verification_status: status(r.verification_status, 'farm business'),
    created_at: str(r, 'created_at', 'farm business'),
    updated_at: str(r, 'updated_at', 'farm business'),
  }
}

export function parseFarmList(body: unknown): FarmBusiness[] {
  const r = obj(body, 'farm business list')
  if (!Array.isArray(r.items)) throw new Error('Unexpected farm business list')
  return r.items.map(parseFarm)
}

export function parseVerification(body: unknown): Verification {
  const r = obj(body, 'verification')
  const s = status(r.verification_status, 'verification')
  if (s === null) throw new Error('Unexpected verification.verification_status')
  // only the masked value is copied: whatever else a body might carry (never the raw identifier) is dropped here
  return {
    verification_id: str(r, 'verification_id', 'verification'),
    farm_business_id: str(r, 'farm_business_id', 'verification'),
    verification_type: str(r, 'verification_type', 'verification'),
    external_id_value_masked: strOrNull(r, 'external_id_value_masked'),
    verification_status: s,
  }
}

export function parseExternalIds(body: unknown): ExternalIdLookup {
  const r = obj(body, 'external id lookup')
  if (!Array.isArray(r.items)) throw new Error('Unexpected external id lookup items')
  return { app_user_id: str(r, 'app_user_id', 'external id lookup'), user_id: str(r, 'user_id', 'external id lookup'), items: r.items.map(parseVerification) }
}

export function parseRoleRow(body: unknown): RoleRow {
  const r = obj(body, 'role row')
  return {
    user_farm_role_id: str(r, 'user_farm_role_id', 'role row'),
    farm_business_id: str(r, 'farm_business_id', 'role row'),
    app_user_id: str(r, 'app_user_id', 'role row'),
    role_code: str(r, 'role_code', 'role row'),
    granted_at: str(r, 'granted_at', 'role row'),
    revoked_at: strOrNull(r, 'revoked_at'),
  }
}

// ---- lists of ADR-0170 (backend WO-112b) --------------------------------------------------------------------------------
/** Verification as the list endpoints return it: requester / processor included, still no raw identifier. */
export interface VerificationItem extends Verification {
  requested_by: string | null
  requested_by_user_id: string | null
  requested_at: string | null
  processed_by: string | null
  processed_by_user_id: string | null
  processed_at: string | null
  /** Only the global pending queue (GET /verifications) carries the account name. */
  business_name: string | null
}

export function parseVerificationItem(body: unknown): VerificationItem {
  const r = obj(body, 'verification')
  return {
    ...parseVerification(body),
    requested_by: strOrNull(r, 'requested_by'),
    requested_by_user_id: strOrNull(r, 'requested_by_user_id'),
    requested_at: strOrNull(r, 'requested_at'),
    processed_by: strOrNull(r, 'processed_by'),
    processed_by_user_id: strOrNull(r, 'processed_by_user_id'),
    processed_at: strOrNull(r, 'processed_at'),
    business_name: strOrNull(r, 'business_name'),
  }
}
export function parseVerificationItems(body: unknown): VerificationItem[] {
  const r = obj(body, 'verification list')
  if (!Array.isArray(r.items)) throw new Error('Unexpected verification list')
  return r.items.map(parseVerificationItem)
}

export interface MemberRole {
  user_farm_role_id: string
  role_code: string
  status: 'ACTIVE' | 'REVOKED'
  granted_at: string | null
}
export interface Member {
  app_user_id: string
  user_id: string
  display_name: string
  /** Masked by the server (010-****-1234). */
  phone_number: string | null
  /** ACTIVE / INVITED / REMOVED / INACTIVE. */
  status: string
  roles: MemberRole[]
}

export function parseMembers(body: unknown): Member[] {
  const r = obj(body, 'member list')
  if (!Array.isArray(r.items)) throw new Error('Unexpected member list')
  return r.items.map((raw) => {
    const m = obj(raw, 'member')
    if (!Array.isArray(m.roles)) throw new Error('Unexpected member.roles')
    return {
      app_user_id: str(m, 'app_user_id', 'member'),
      user_id: str(m, 'user_id', 'member'),
      display_name: str(m, 'display_name', 'member'),
      phone_number: strOrNull(m, 'phone_number'),
      status: str(m, 'status', 'member'),
      roles: m.roles.map((x) => {
        const role = obj(x, 'member role')
        const st = role.status
        if (st !== 'ACTIVE' && st !== 'REVOKED') throw new Error('Unexpected member role.status')
        return { user_farm_role_id: str(role, 'user_farm_role_id', 'member role'), role_code: str(role, 'role_code', 'member role'), status: st, granted_at: strOrNull(role, 'granted_at') }
      }),
    }
  })
}
