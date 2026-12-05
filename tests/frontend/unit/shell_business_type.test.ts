// @trace FR-AUTH-13 FR-AUTH-06
// WO-330 (ADR-0179 decision 2): /auth/me memberships carry business_type (read only). The access store exposes the active farm's account type and whether it is a
// preparation account, so the money buttons can be disabled up front. Absent = unknown (never "preparation", never an error). No TC- prefix: supporting evidence.
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import { parseMe } from '@/shell/me'
import { useAccessStore } from '@/shell/access'
import { useAuthStore } from '@/stores/auth'

const ms = (farm: string, type: string | undefined, role = 'FARM_OWNER') => ({
  farm_business_id: farm, farm_name: `농가 ${farm}`, ...(type === undefined ? {} : { business_type: type }), role_code: role, data_scope: 'ALL_FARM', permissions: ['SALES_VIEW'],
})
const body = (memberships: unknown[]) => ({ user: { app_user_id: 'u1', user_id: 'farmer01', display_name: '김농부', status: 'ACTIVE', primary_role_code: 'FARM_OWNER' }, memberships, global_permissions: [] })

function setup(answer: unknown) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  auth.bindClient({ get: async () => answer } as never)
  return useAccessStore()
}

describe('parseMe: business_type', () => {
  it('reads the account type of each membership', () => {
    const me = parseMe(body([ms('f1', 'FARM_STARTUP_PREP'), ms('f2', 'INDIVIDUAL_FARMER')]))
    expect(me.memberships.map((m) => m.business_type)).toEqual(['FARM_STARTUP_PREP', 'INDIVIDUAL_FARMER'])
  })
  it('absent is unknown (null), not an error', () => {
    expect(parseMe(body([ms('f1', undefined)])).memberships[0].business_type).toBeNull()
  })
  it('a non-string value is an error (fail-closed)', () => {
    expect(() => parseMe(body([{ ...ms('f1', 'X'), business_type: 5 }]))).toThrow()
  })
})

describe('access store: account type of the active farm', () => {
  it('a preparation account is recognised for the active farm only', async () => {
    const a = setup(body([ms('f1', 'FARM_STARTUP_PREP'), ms('f2', 'INDIVIDUAL_FARMER')]))
    await a.reload()
    expect(a.activeFarmId).toBe('f1')
    expect(a.activeBusinessType).toBe('FARM_STARTUP_PREP')
    expect(a.isPrepAccount).toBe(true)
    a.setActiveFarm('f2')
    expect(a.activeBusinessType).toBe('INDIVIDUAL_FARMER')
    expect(a.isPrepAccount).toBe(false)
  })
  it('unknown or not loaded is never a preparation account', async () => {
    const a = setup(body([ms('f1', undefined)]))
    expect(a.isPrepAccount).toBe(false)
    await a.reload()
    expect(a.activeBusinessType).toBeNull()
    expect(a.isPrepAccount).toBe(false)
  })
})
