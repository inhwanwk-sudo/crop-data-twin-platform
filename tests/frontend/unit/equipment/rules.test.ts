// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-05 FR-EQUIP-06 FR-EQUIP-07
// Pure rules of SCR-EQUIP-01 (WO-228): labels, correction form validation and PATCH body (API field names), action availability
// (ADR-0057/0061), class grouping (ADR-0076) and the money rule for FIELD_WORKER (ADR-0176: no rate/amount is ever sent).
import {
  BASIS_FORMULA,
  basisLabel,
  buildPatchBody,
  correctionAction,
  formFromUsage,
  formatNumber,
  groupByClass,
  isCancelledUsage,
  isZeroCorrection,
  ownershipLabel,
  shareOf,
  validateCorrection,
} from '@/features/equipment/rules'
import type { UsageRecord } from '@/features/equipment/types'

const usage = (o: Partial<UsageRecord> = {}): UsageRecord => ({
  equipment_usage_id: 'u1',
  work_log_id: 'l1',
  equipment_code_id: 'c1',
  equipment_code: 'TRACTOR',
  equipment_class: 'COMMON',
  equipment_name: '트랙터',
  ownership_type: 'OWNED',
  usage_hours: 3,
  usage_area_m2: null,
  rate_basis: 'HOUR',
  unit_rate_amount: 10000,
  total_cost_amount: 30000,
  is_cancelled: false,
  updated_at: '2027-05-09T01:00:00+00:00',
  warnings: [],
  ...o,
})

describe('labels and calculation basis (FR-EQUIP-01/02)', () => {
  it('names ownership and basis in Korean and states the formula of each basis', () => {
    expect(ownershipLabel('OWNED')).toBe('보유')
    expect(ownershipLabel('RENTED')).toBe('임차')
    expect(basisLabel('HOUR')).toBe('시간 기준')
    expect(basisLabel('AREA')).toBe('면적 기준')
    expect(basisLabel('FLAT')).toBe('정액')
    expect(basisLabel(null)).toBe('단가 없음')
    expect(BASIS_FORMULA.HOUR).toContain('사용시간')
    expect(BASIS_FORMULA.AREA).toContain('㎡')
    expect(BASIS_FORMULA.FLAT).toContain('단가')
  })
  it('formats numbers with thousands separators and at most two decimals', () => {
    expect(formatNumber(1234567.5)).toBe('1,234,567.5')
    expect(formatNumber(0)).toBe('0')
    expect(formatNumber(null)).toBe('-')
  })
  it('share of a total is a rounded percent, 0 for an empty total', () => {
    expect(shareOf(30000, 80000)).toBe(38)
    expect(shareOf(5, 0)).toBe(0)
  })
  it('a usage with hours and area both 0 is a cancelled row', () => {
    expect(isCancelledUsage(usage({ usage_hours: 0, usage_area_m2: 0 }))).toBe(true)
    expect(isCancelledUsage(usage({ usage_hours: 0, usage_area_m2: null }))).toBe(false)
    expect(isCancelledUsage(usage())).toBe(false)
  })
})

describe('class grouping (FR-EQUIP-05/06, ADR-0076: class totals come from the parent hierarchy)', () => {
  const details = [
    { detail_id: 'A', parent_detail_id: null, detail_code: 'COMMON', detail_name: '공통 장비' },
    { detail_id: 'B', parent_detail_id: null, detail_code: 'RICE_SPECIFIC', detail_name: '벼 전용 장비' },
    { detail_id: 'T', parent_detail_id: 'A', detail_code: 'TRACTOR', detail_name: '트랙터' },
    { detail_id: 'K', parent_detail_id: 'B', detail_code: 'COMBINE', detail_name: '콤바인' },
  ]
  const rows = [
    { equipment_code_id: 'T', equipment_code: 'TRACTOR', equipment_name: '트랙터', usage_count: 2, usage_hours: 5, usage_area_m2: 0, total_cost_amount: 30000 },
    { equipment_code_id: 'K', equipment_code: 'COMBINE', equipment_name: '콤바인', usage_count: 1, usage_hours: 0, usage_area_m2: 1000, total_cost_amount: 50000 },
    { equipment_code_id: 'X', equipment_code: 'ODD', equipment_name: '기타', usage_count: 1, usage_hours: 1, usage_area_m2: 0, total_cost_amount: 100 },
  ]
  it('groups rows under their class with class totals; an unknown code goes to a last group', () => {
    const g = groupByClass(rows, details)
    expect(g.map((x) => x.name)).toEqual(['공통 장비', '벼 전용 장비', '분류 확인 불가'])
    expect(g[0].total_cost_amount).toBe(30000)
    expect(g[1].rows[0].equipment_code).toBe('COMBINE')
    expect(g[2].rows[0].equipment_code).toBe('ODD')
  })
  it('without the master list every row falls into the single unknown group (no error)', () => {
    const g = groupByClass(rows, [])
    expect(g).toHaveLength(1)
    expect(g[0].rows).toHaveLength(3)
  })
})

describe('correction form (FR-EQUIP-07)', () => {
  it('starts from the current values; money fields only when money is shown', () => {
    expect(formFromUsage(usage(), true)).toEqual({ ownership_type: 'OWNED', usage_hours: '3', usage_area_m2: '', rate_basis: 'HOUR', unit_rate_amount: '10000', reason: '' })
    const fw = formFromUsage(usage(), false)
    expect(fw.rate_basis).toBe('')
    expect(fw.unit_rate_amount).toBe('')
  })
  it('requires a reason and non-negative numbers; an emptied quantity that had a value must be 0', () => {
    const f = formFromUsage(usage(), true)
    expect(validateCorrection(f, true, usage()).reason).toBe('정정 사유를 입력해 주세요.')
    expect(validateCorrection({ ...f, reason: '입력 오류', usage_hours: '-1' }, true, usage()).usage_hours).toMatch(/0 이상/)
    expect(validateCorrection({ ...f, reason: '입력 오류', usage_hours: '' }, true, usage()).usage_hours).toMatch(/0/)
    expect(validateCorrection({ ...f, reason: '입력 오류', usage_hours: 'abc' }, true, usage()).usage_hours).toMatch(/숫자/)
  })
  it('a unit rate needs a basis; the HOUR/AREA basis needs its quantity', () => {
    const f = { ...formFromUsage(usage(), true), reason: 'r', usage_hours: '4' }
    expect(validateCorrection({ ...f, rate_basis: '' }, true, usage()).rate_basis).toMatch(/기준/)
    expect(validateCorrection({ ...f, rate_basis: 'AREA', usage_area_m2: '' }, true, usage()).usage_area_m2).toMatch(/면적/)
    expect(validateCorrection({ ...f, rate_basis: 'FLAT' }, true, usage())).toEqual({})
  })
  it('both quantities 0 is the cancel correction', () => {
    const f = { ...formFromUsage(usage(), true), reason: 'r', usage_hours: '0', usage_area_m2: '0' }
    expect(isZeroCorrection(f)).toBe(true)
    expect(validateCorrection(f, true, usage())).toEqual({})
    expect(isZeroCorrection({ ...f, usage_area_m2: '' })).toBe(false)
  })
  it('sends only changed fields plus reason and the optimistic-lock stamp', () => {
    const f = { ...formFromUsage(usage(), true), reason: '시간 오기입', usage_hours: '4' }
    expect(buildPatchBody(f, usage(), true)).toEqual({ usage_hours: 4, reason: '시간 오기입', expected_updated_at: '2027-05-09T01:00:00+00:00' })
  })
  it('FIELD_WORKER never sends a rate, a basis or an amount (ADR-0176)', () => {
    const f = { ...formFromUsage(usage(), false), reason: 'r', usage_hours: '4', rate_basis: 'FLAT', unit_rate_amount: '999' }
    const body = buildPatchBody(f, usage(), false)
    expect(Object.keys(body).sort()).toEqual(['expected_updated_at', 'reason', 'usage_hours'])
    expect(JSON.stringify(body)).not.toMatch(/unit_rate|rate_basis|total_cost|amount/)
  })
  it('detects "nothing changed"', () => {
    const f = { ...formFromUsage(usage(), true), reason: 'r' }
    expect(validateCorrection(f, true, usage())._form).toMatch(/변경/)
  })
})

describe('correction action availability (ADR-0057/0061)', () => {
  it('no permission = hidden; cancelled row = visible but disabled with the reason; closed month likewise', () => {
    expect(correctionAction(usage(), { canEdit: false, locked: false })).toMatchObject({ visible: false })
    expect(correctionAction(usage(), { canEdit: true, locked: false })).toEqual({ visible: true, enabled: true, reason: '' })
    const c = correctionAction(usage({ is_cancelled: true }), { canEdit: true, locked: false })
    expect(c).toMatchObject({ visible: true, enabled: false })
    expect(c.reason).toMatch(/다시 정정할 수 없습니다/)
    const l = correctionAction(usage(), { canEdit: true, locked: true })
    expect(l).toMatchObject({ visible: true, enabled: false })
    expect(l.reason).toMatch(/마감/)
  })
})
