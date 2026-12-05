// @trace FR-CYCLE-01 FR-CYCLE-03 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// Strict response parsing of the crop-cycle API (API spec Core v1.26 section 3; row shape of backend WO-201). A body of
// another shape is an error, never "empty". No TC- prefix: the defined FE cases are E2E only.
import { describe, expect, it } from 'vitest'
import { STATUS_LABEL, parseCycle, parseCycles, parseHistory } from '@/features/crop_cycle/types'

const row = (p: Record<string, unknown> = {}) => ({
  crop_cycle_id: '2027-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001',
  farm_business_id: 'farm-1',
  field_id: 'f1',
  field_plot_id: null,
  plot_code: null,
  season_year: 2027,
  crop_id: 'c1',
  variety_id: 'v1',
  cultivation_type: 'TRANSPLANT_GENERAL',
  cycle_seq: 1,
  cultivation_area_m2: null,
  status: 'PLANNED',
  planned_start_date: '2027-04-01',
  actual_start_date: null,
  end_date: null,
  target_harvest_qty: 5000,
  target_revenue_amount: 9000000,
  crop_code: 'RICE',
  variety_code: 'SINDONGJIN',
  variety_review_status: 'APPROVED',
  cultivation_type_review_status: 'DRAFT',
  created_at: '2026-11-20T00:00:00+00:00',
  ...p,
})

describe('crop-cycle response parsing', () => {
  it('parses a cycle row and keeps the server composed id', () => {
    const c = parseCycle(row())
    expect(c.crop_cycle_id).toBe('2027-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001')
    expect(c.status).toBe('PLANNED')
    expect(c.cultivation_type_review_status).toBe('DRAFT')
    expect(c.target_harvest_qty).toBe(5000)
  })
  it('a missing target_revenue_amount (FIELD_WORKER payload) is "not sent", not zero and not null', () => {
    const { target_revenue_amount: _t, ...noRevenue } = row()
    void _t
    expect(parseCycle(noRevenue).target_revenue_amount).toBeUndefined()
    expect(parseCycle(row({ target_revenue_amount: null })).target_revenue_amount).toBeNull()
  })
  it('rejects a body without items, a row without its key or with an unknown status', () => {
    expect(() => parseCycles({})).toThrow()
    expect(() => parseCycles(null)).toThrow()
    expect(() => parseCycles({ items: [{ field_id: 'f1' }] })).toThrow()
    expect(() => parseCycles({ items: [row({ status: 'COMPLETED' })] })).toThrow()
  })
  it('a numeric string from the server is read as a number, garbage is an error', () => {
    expect(parseCycle(row({ target_harvest_qty: '4500.5' })).target_harvest_qty).toBe(4500.5)
    expect(() => parseCycle(row({ target_harvest_qty: 'abc' }))).toThrow()
  })
  it('unknown review statuses drop to null instead of being trusted', () => {
    expect(parseCycle(row({ variety_review_status: 'WEIRD' })).variety_review_status).toBeNull()
  })
  it('parses history rows (previous status may be null) and rejects other shapes', () => {
    const items = parseHistory({ crop_cycle_id: 'x', items: [{ history_id: 'h1', crop_cycle_id: 'x', previous_status: null, new_status: 'PLANNED', reason: null, changed_by: 'u1', changed_at: '2027-04-01T00:00:00+00:00' }] })
    expect(items[0].previous_status).toBeNull()
    expect(items[0].new_status).toBe('PLANNED')
    expect(() => parseHistory({})).toThrow()
  })
  it('has a Korean label for each of the seven states (FR-CYCLE-03)', () => {
    expect(Object.keys(STATUS_LABEL)).toEqual(['PLANNED', 'IN_PROGRESS', 'HARVESTED', 'SETTLED', 'CLOSED', 'CANCELLED', 'FAILED'])
    expect(STATUS_LABEL.PLANNED).toBe('계획')
    expect(STATUS_LABEL.FAILED).toBe('실패')
  })
})
