// @trace FR-AUTH-11 FR-AUTH-24
// Invitation response shapes (API spec Core v1.26 section 14). Parsed strictly: a body that does not match is an error,
// never an empty list (fail-closed). The phone number arrives masked (010-****-1234); the full number never reaches the UI.

export const STATUSES = ['PENDING', 'ACCEPTED', 'DECLINED', 'EXPIRED', 'CANCELLED'] as const
export type InvitationStatus = (typeof STATUSES)[number]

export interface Invitation {
  invitation_id: string
  farm_business_id: string
  invited_phone_number: string
  invited_role_code: string
  invited_by: string | null
  status: InvitationStatus
  invited_at: string
  expires_at: string
  responded_at: string | null
}

/** Answer of POST /invitations/{id}/accept: the invitation plus the membership it created. */
export interface AcceptResult extends Invitation {
  role_code: string
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
function str(v: unknown, what: string): string {
  if (typeof v !== 'string') throw new Error(`invitation: ${what} must be a string`)
  return v
}
const strOrNull = (v: unknown, what: string): string | null => (v === null || v === undefined ? null : str(v, what))

export function parseInvitation(body: unknown): Invitation {
  if (!isObj(body)) throw new Error('invitation: unexpected body')
  const status = str(body.status, 'status')
  if (!(STATUSES as readonly string[]).includes(status)) throw new Error(`invitation: unknown status ${status}`)
  return {
    invitation_id: str(body.invitation_id, 'invitation_id'),
    farm_business_id: str(body.farm_business_id, 'farm_business_id'),
    invited_phone_number: str(body.invited_phone_number, 'invited_phone_number'),
    invited_role_code: str(body.invited_role_code, 'invited_role_code'),
    invited_by: strOrNull(body.invited_by, 'invited_by'),
    status: status as InvitationStatus,
    invited_at: str(body.invited_at, 'invited_at'),
    expires_at: str(body.expires_at, 'expires_at'),
    responded_at: strOrNull(body.responded_at, 'responded_at'),
  }
}

export function parseInvitationList(body: unknown): Invitation[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('invitations: unexpected body')
  return body.items.map(parseInvitation)
}

export function parseAcceptResult(body: unknown): AcceptResult {
  const base = parseInvitation(body)
  const role = isObj(body) && typeof body.role_code === 'string' ? body.role_code : base.invited_role_code
  return { ...base, role_code: role }
}
