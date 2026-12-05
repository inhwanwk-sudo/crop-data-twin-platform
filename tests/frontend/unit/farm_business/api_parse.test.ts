// @trace FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-14 FR-AUTH-01
// Boundary parsing of the farm-business API bodies (API spec Core v1.26 section 14; backend WO-104/105). A body of an
// unexpected shape throws instead of rendering a half-filled screen. No TC- prefix: claims no defined case.
import { describe, expect, it } from 'vitest'
import { parseExternalIds, parseFarm, parseFarmList, parseMembers, parseRoleRow, parseVerification, parseVerificationItems } from '@/features/farm_business/types'

const farm = (p: Record<string, unknown> = {}) => ({
  farm_business_id: 'f1',
  business_name: '무안농장',
  business_type: 'INDIVIDUAL_FARMER',
  is_active: true,
  location: null,
  labor_hours_per_day: 8,
  representative: { user_id: 'farmer01', username: '김농부', phone_number: '010-****-5678' },
  verification_status: null,
  created_at: '2026-11-19T09:00:00+00:00',
  updated_at: '2026-11-19T09:00:00+00:00',
  ...p,
})

describe('parseFarm / parseFarmList', () => {
  it('reads the account body incl. the representative and the derived verification status', () => {
    const f = parseFarm(farm({ verification_status: 'PENDING' }))
    expect(f.business_name).toBe('무안농장')
    expect(f.representative.user_id).toBe('farmer01')
    expect(f.verification_status).toBe('PENDING')
  })
  it('a missing representative is tolerated (nullable columns), a missing id is not', () => {
    expect(parseFarm(farm({ representative: { user_id: null, username: null, phone_number: null } })).representative.user_id).toBeNull()
    expect(() => parseFarm(farm({ farm_business_id: undefined }))).toThrow()
    expect(() => parseFarm('x')).toThrow()
  })
  it('an unknown verification status is an error, not silently shown', () => {
    expect(() => parseFarm(farm({ verification_status: 'WEIRD' }))).toThrow()
  })
  it('list = {items: [...]}', () => {
    expect(parseFarmList({ items: [farm(), farm({ farm_business_id: 'f2' })] })).toHaveLength(2)
    expect(() => parseFarmList({})).toThrow()
  })
})

describe('parseVerification / parseExternalIds', () => {
  const v = (p: Record<string, unknown> = {}) => ({
    verification_id: 'v1',
    farm_business_id: 'f1',
    verification_type: 'FARM_BUSINESS_REG_NO',
    external_id_value_masked: '***-**-*7890',
    verification_status: 'PENDING',
    verified_by: null,
    verified_at: null,
    created_at: '2026-11-19T09:00:00+00:00',
    ...p,
  })
  it('keeps only the masked value; a self declaration has none', () => {
    expect(parseVerification(v()).external_id_value_masked).toBe('***-**-*7890')
    expect(parseVerification(v({ verification_type: 'SELF_DECLARATION', external_id_value_masked: null })).external_id_value_masked).toBeNull()
  })
  it('never exposes a field called external_id_value', () => {
    const parsed = parseVerification(v({ external_id_value: '123-45-67890' }))
    expect(Object.keys(parsed)).not.toContain('external_id_value')
  })
  it('external-id lookup body: target user + items with ids', () => {
    const r = parseExternalIds({ app_user_id: 'u1', user_id: 'farmer01', items: [{ verification_id: 'v1', farm_business_id: 'f1', verification_type: 'CORP_REG_NO', external_id_value_masked: '****1234', verification_status: 'APPROVED' }] })
    expect(r.items[0].verification_id).toBe('v1')
    expect(() => parseExternalIds({ items: 'x' })).toThrow()
  })
})

describe('parseRoleRow', () => {
  it('role grant/revoke answer: one row per (user, account, role)', () => {
    const r = parseRoleRow({ user_farm_role_id: 'r1', farm_business_id: 'f1', app_user_id: 'u2', role_code: 'FARM_MANAGER', granted_at: '2026-11-19T09:00:00+00:00', granted_by: 'u1', revoked_at: null, revoked_by: null })
    expect(r.role_code).toBe('FARM_MANAGER')
    expect(r.revoked_at).toBeNull()
    expect(() => parseRoleRow({ role_code: 'X' })).toThrow()
  })
})

// WO-112c: list bodies of ADR-0170 (backend WO-112b RESULT section 4).
describe('parseMembers (GET /farm-businesses/{id}/members)', () => {
  const member = (p: Record<string, unknown> = {}) => ({
    app_user_id: 'u1',
    user_id: 'member02',
    display_name: '이구성',
    phone_number: '010-****-1234',
    status: 'ACTIVE',
    roles: [{ user_farm_role_id: 'r1', role_code: 'FARM_MANAGER', status: 'ACTIVE', granted_at: '2026-11-19T09:00:00+00:00' }],
    ...p,
  })
  it('keeps one entry per role row with the id that revokes it, and the masked phone', () => {
    const [m] = parseMembers({
      items: [member({ roles: [{ user_farm_role_id: 'r1', role_code: 'FARM_MANAGER', status: 'ACTIVE', granted_at: null }, { user_farm_role_id: 'r2', role_code: 'SALES_MANAGER', status: 'REVOKED', granted_at: null }] })],
    })
    expect(m.roles.map((r) => [r.user_farm_role_id, r.status])).toEqual([['r1', 'ACTIVE'], ['r2', 'REVOKED']])
    expect(m.phone_number).toBe('010-****-1234')
  })
  it('a member without roles (invited) is allowed; a bad role status or a body without items is an error', () => {
    expect(parseMembers({ items: [member({ roles: [], status: 'INVITED' })] })[0].roles).toEqual([])
    expect(() => parseMembers({ items: [member({ roles: [{ user_farm_role_id: 'r', role_code: 'X', status: 'WEIRD' }] })] })).toThrow()
    expect(() => parseMembers({})).toThrow()
  })
})

describe('parseVerificationItems (GET .../verifications, GET /verifications)', () => {
  const item = (p: Record<string, unknown> = {}) => ({
    verification_id: 'v1',
    farm_business_id: 'f1',
    verification_type: 'SELF_DECLARATION',
    external_id_value_masked: null,
    verification_status: 'PENDING',
    requested_by: 'u9',
    requested_by_user_id: 'owner02',
    requested_at: '2026-11-19T09:00:00+00:00',
    processed_by: null,
    processed_by_user_id: null,
    processed_at: null,
    business_name: '무안 공동영농',
    ...p,
  })
  it('reads requester, processor and the account name of the global queue', () => {
    const [v] = parseVerificationItems({ items: [item()] })
    expect(v.requested_by).toBe('u9')
    expect(v.business_name).toBe('무안 공동영농')
    expect(v.processed_by).toBeNull()
  })
  it('never exposes a raw identifier even if a body carried one', () => {
    const [v] = parseVerificationItems({ items: [item({ external_id_value: '123-45-67890' })] })
    expect(Object.keys(v)).not.toContain('external_id_value')
  })
  it('a body without items is an error', () => {
    expect(() => parseVerificationItems({ items: 'x' })).toThrow()
  })
})
