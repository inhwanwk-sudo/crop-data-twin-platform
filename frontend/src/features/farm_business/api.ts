// @trace FR-AUTH-01 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-14 FR-AUTH-15 FR-AUTH-17 FR-AUTH-23
// SCR-ACCOUNT-01 API calls (API spec Core v1.26 section 14). Lists of ADR-0170 (backend WO-112b): members of an account, verifications of an account,
// and the platform SYS_ADMIN's pending queue. The WO-112 workaround (GET /users/{me}/external-id) is no longer used by the screen.
import { useAuthStore } from '@/stores/auth'
import {
  parseFarm,
  parseFarmList,
  parseMembers,
  parseRoleRow,
  parseVerification,
  parseVerificationItems,
  type FarmBusiness,
  type Member,
  type RoleRow,
  type Verification,
  type VerificationItem,
} from './types'

const api = () => useAuthStore().api()

export interface ListFilter {
  q?: string
  business_type?: string
  verification_status?: string
}

/** Data scope is applied by the server: a platform SYS_ADMIN gets every account, everybody else the accounts they belong to. */
export async function listFarms(filter: ListFilter = {}): Promise<FarmBusiness[]> {
  const query: Record<string, string> = {}
  if (filter.q?.trim()) query.q = filter.q.trim()
  if (filter.business_type) query.business_type = filter.business_type
  if (filter.verification_status) query.verification_status = filter.verification_status
  return parseFarmList(await api().get('/farm-businesses', Object.keys(query).length > 0 ? { query } : undefined))
}
export async function createFarm(body: { business_name: string; business_type: string }): Promise<FarmBusiness> {
  return parseFarm(await api().post('/farm-businesses', body))
}
export async function patchFarm(id: string, body: Record<string, unknown>): Promise<FarmBusiness> {
  return parseFarm(await api().patch(`/farm-businesses/${id}`, body))
}
export async function convertFarm(id: string, body: { business_type: string; reason?: string }): Promise<FarmBusiness> {
  return parseFarm(await api().post(`/farm-businesses/${id}/convert`, body))
}

export async function submitVerification(farmId: string, body: { verification_type: string; external_id_value: string }): Promise<Verification> {
  return parseVerification(await api().post(`/farm-businesses/${farmId}/verifications`, body))
}
export async function decideVerification(id: string, approve: boolean, reason?: string): Promise<Verification> {
  return parseVerification(await api().post(`/verifications/${id}/${approve ? 'approve' : 'reject'}`, approve ? undefined : { reason }))
}
/** GET /farm-businesses/{id}/verifications (ACCOUNT_VERIFY of that account): masked values only, requester and processor included. */
export async function listVerifications(farmId: string): Promise<VerificationItem[]> {
  return parseVerificationItems(await api().get(`/farm-businesses/${farmId}/verifications`))
}
/** GET /verifications?status=PENDING: the platform SYS_ADMIN's queue of non-corporate self declarations (BMD-0016). */
export async function listPendingVerifications(): Promise<VerificationItem[]> {
  return parseVerificationItems(await api().get('/verifications', { query: { status: 'PENDING' } }))
}
/** GET /farm-businesses/{id}/members (AUTH_ROLE_GRANT: FARM_OWNER, SYS_ADMIN). One role row = one entry, `user_farm_role_id` revokes it. */
export async function listMembers(farmId: string): Promise<Member[]> {
  return parseMembers(await api().get(`/farm-businesses/${farmId}/members`))
}

export async function grantRole(appUserId: string, body: { role_code: string; farm_business_id: string; data_scope_code?: string }): Promise<RoleRow> {
  return parseRoleRow(await api().post(`/users/${appUserId}/roles`, body))
}
export async function revokeRole(appUserId: string, roleRowId: string, reason: string): Promise<RoleRow> {
  return parseRoleRow(await api().post(`/users/${appUserId}/roles/${roleRowId}/revoke`, { reason }))
}
/** role -> data scope codes of the seed (read only, AUTH_ROLE_GRANT). */
export async function roleDataScopes(farmId: string): Promise<Record<string, string[]>> {
  const body = (await api().get('/role-data-scopes', { query: { farm_business_id: farmId } })) as { items?: unknown }
  if (!body || !Array.isArray(body.items)) throw new Error('role-data-scopes: unexpected body')
  const out: Record<string, string[]> = {}
  for (const it of body.items) {
    const r = it as Record<string, unknown>
    if (typeof r.role_code !== 'string' || typeof r.data_scope_code !== 'string') throw new Error('role-data-scopes: unexpected item')
    ;(out[r.role_code] ??= []).push(r.data_scope_code)
  }
  return out
}
