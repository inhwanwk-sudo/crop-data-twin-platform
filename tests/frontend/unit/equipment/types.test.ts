// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-07
// Response parsers of the equipment API (boundary validation: another shape is an error, never "empty").
import { parseCycles, parseLogs, parseSummary, parseUsage, parseUsages } from '@/features/equipment/types'

const usageBody = {
  equipment_usage_id: 'u1', work_log_id: 'l1', equipment_code_id: 'c1', equipment_code: 'TRACTOR', equipment_class: 'COMMON', equipment_name: '트랙터',
  ownership_type: 'OWNED', usage_hours: 3, usage_area_m2: null, rate_basis: 'HOUR', unit_rate_amount: 10000, total_cost_amount: 30000, cost_amount: 30000,
  is_cancelled: false, updated_at: '2027-05-09T01:00:00+00:00', warnings: [{ code: 'UNIT_RATE_MISSING', message: '단가가 없어' }],
}

describe('usage parsing', () => {
  it('reads a usage with warnings', () => {
    const u = parseUsage(usageBody)
    expect(u.equipment_code).toBe('TRACTOR')
    expect(u.warnings[0].code).toBe('UNIT_RATE_MISSING')
    expect(u.total_cost_amount).toBe(30000)
  })
  it('a FIELD_WORKER response has no amount keys: they stay undefined, not 0', () => {
    const { unit_rate_amount: a, total_cost_amount: b, cost_amount: c, ...fw } = usageBody
    void a
    void b
    void c
    const u = parseUsage(fw)
    expect(u.unit_rate_amount).toBeUndefined()
    expect(u.total_cost_amount).toBeUndefined()
  })
  it('rejects a body of another shape', () => {
    expect(() => parseUsages({ rows: [] })).toThrow()
    expect(() => parseUsage({ ...usageBody, ownership_type: undefined })).toThrow()
  })
})

describe('cost summary parsing (API Core section 8: totals / by_ownership / by_rate_basis / by_equipment)', () => {
  const g = { usage_count: 1, usage_hours: 3, usage_area_m2: 0, total_cost_amount: 30000 }
  it('reads the four parts', () => {
    const s = parseSummary({ crop_cycle_id: 'C', totals: g, by_ownership: [{ ownership_type: 'OWNED', ...g }], by_rate_basis: [{ rate_basis: 'HOUR', ...g }], by_equipment: [{ equipment_code_id: 'c1', equipment_code: 'TRACTOR', equipment_name: '트랙터', ...g }] })
    expect(s.totals.total_cost_amount).toBe(30000)
    expect(s.by_ownership[0].ownership_type).toBe('OWNED')
    expect(s.by_equipment[0].equipment_code).toBe('TRACTOR')
  })
  it('rejects a body without totals', () => {
    expect(() => parseSummary({ crop_cycle_id: 'C' })).toThrow()
  })
})

describe('lookups', () => {
  it('parses work logs and crop cycles', () => {
    expect(parseLogs({ items: [{ work_log_id: 'l1', crop_cycle_id: 'C', log_date: '2027-05-09', work_code: 'W', work_name: '파종' }] })[0].work_name).toBe('파종')
    expect(parseCycles({ items: [{ crop_cycle_id: 'C', status: 'IN_PROGRESS' }] })[0].crop_cycle_id).toBe('C')
    expect(() => parseCycles({})).toThrow()
  })
})
