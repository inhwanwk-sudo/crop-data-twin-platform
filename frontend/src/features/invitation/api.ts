// @trace FR-AUTH-11 FR-AUTH-24
// SCR-ACCOUNT-03/04 API calls (API spec Core v1.26 section 14). The invitation endpoints passed qa-level backend tests
// (WO-106/106c). There is NO "received invitations" list and NO GET /invitations/{id} (PD-106 #3): the invitee comes in
// through the invitation link and the id in it.
import { useAuthStore } from '@/stores/auth'
import { parseAcceptResult, parseInvitation, parseInvitationList, type AcceptResult, type Invitation } from './types'

const api = () => useAuthStore().api()

export async function listInvitations(farmId: string): Promise<Invitation[]> {
  return parseInvitationList(await api().get(`/farm-businesses/${farmId}/invitations`))
}
export async function sendInvitation(farmId: string, body: { invited_phone_number: string; invited_role_code: string }): Promise<Invitation> {
  return parseInvitation(await api().post(`/farm-businesses/${farmId}/invitations`, body))
}
export async function cancelInvitation(id: string, reason: string): Promise<Invitation> {
  return parseInvitation(await api().post(`/invitations/${id}/cancel`, { reason }))
}
export async function acceptInvitation(id: string): Promise<AcceptResult> {
  return parseAcceptResult(await api().post(`/invitations/${id}/accept`))
}
export async function declineInvitation(id: string, body: { reason?: string }): Promise<Invitation> {
  return parseInvitation(await api().post(`/invitations/${id}/decline`, body))
}

/** SYS_ADMIN supervision: accounts (GET /farm-businesses, role-gated server side, PD-31). Only id and name are used. */
export async function listAccounts(): Promise<Array<{ farm_business_id: string; business_name: string }>> {
  const body = (await api().get('/farm-businesses')) as { items?: unknown }
  if (!body || !Array.isArray(body.items)) throw new Error('farm-businesses: unexpected body')
  return body.items.map((i) => {
    const r = i as Record<string, unknown>
    if (typeof r.farm_business_id !== 'string' || typeof r.business_name !== 'string') throw new Error('farm-businesses: unexpected item')
    return { farm_business_id: r.farm_business_id, business_name: r.business_name }
  })
}
