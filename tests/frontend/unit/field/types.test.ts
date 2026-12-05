// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-04 FR-AUTH-02
// Strict response parsing of the field API (list body {"items":[...]}); a body of another shape is an error, never "empty".
import { describe, expect, it } from 'vitest'
import { parseAssignments, parseCycles, parseFields, parseLeases, parsePlots, runningCycles } from '@/features/field/types'

describe('field response parsing', () => {
  it('parses a field row and tolerates null optional columns', () => {
    const [f] = parseFields({
      items: [{ field_id: 'f1', farm_business_id: 'farm-1', field_code: 'A01', name: '앞논', location: null, address: null, lot_number: null, area_m2: 3300, soil_type: '식양토', irrigation_type: null, drainage_type: 'GOOD', ownership_type: 'LEASED', owner_id: 'owner01', cancelled_at: null, cancel_reason: null, extra: 1 }],
    })
    expect(f.field_code).toBe('A01')
    expect(f.drainage_type).toBe('GOOD')
    expect(f.location).toBeNull()
  })
  it('rejects a body without items or with a row missing its key', () => {
    expect(() => parseFields({})).toThrow()
    expect(() => parseFields({ items: [{ name: 'x' }] })).toThrow()
    expect(() => parsePlots(null)).toThrow()
  })
  it('drops an unknown drainage/ownership value to null instead of trusting it', () => {
    const [f] = parseFields({ items: [{ field_id: 'f1', field_code: 'A01', name: 'x', drainage_type: 'WET', ownership_type: 'RENT' }] })
    expect(f.drainage_type).toBeNull()
    expect(f.ownership_type).toBeNull()
  })
  it('parses plots, leases and assignments', () => {
    expect(parsePlots({ items: [{ plot_id: 'p1', field_id: 'f1', plot_code: 'A', plot_name: null, area_m2: 6000, cancelled_at: null }] })[0].plot_code).toBe('A')
    expect(parseLeases({ items: [{ lease_contract_id: 'c1', field_id: 'f1', lessor_name: '김', contract_start_date: '2027-03-01', contract_end_date: '2028-02-29', rent_amount: 1, is_renewed: false, cancelled_at: null }] })[0].rent_amount).toBe(1)
    const a = parseAssignments({ items: [{ field_assignment_id: 'a1', field_id: 'f1', crop_cycle_id: '2027A01RICE', app_user_id: 'u', user_id: 'worker01', username: '박작업', assigned_at: '2026-11-19T00:00:00+00:00', ended_at: null, end_reason: null, is_current: true }] })
    expect(a[0].is_current).toBe(true)
  })
  it('keeps only running cycles (PLANNED, IN_PROGRESS, HARVESTED) with their plot link', () => {
    const cycles = parseCycles({ items: [
      { crop_cycle_id: 'c1', field_id: 'f1', field_plot_id: 'p1', status: 'IN_PROGRESS' },
      { crop_cycle_id: 'c2', field_id: 'f1', field_plot_id: null, status: 'COMPLETED' },
      { crop_cycle_id: 'c3', field_id: 'f1', status: 'PLANNED' },
    ] })
    expect(runningCycles(cycles).map((c) => c.crop_cycle_id)).toEqual(['c1', 'c3'])
  })
})
