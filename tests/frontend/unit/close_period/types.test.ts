// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09
// Strict parsing of the close-period responses (real backend shapes of WO-310, RESULT-WO-310 section 2 and 6): a body of another shape is an error,
// never an empty screen.
import { describe, expect, it } from 'vitest'
import { parseCloseStatus, parseCycles, parseFarmType, parsePeriod, parseReopenList } from '@/features/close_period/types'

const period = {
  close_period_id: 'c1', farm_business_id: 'f1', crop_cycle_id: null, close_type: 'MONTHLY_CLOSE', period_year_month: '2027-04', is_active: true,
  closed_at: '2027-05-10T01:00:00+00:00', closed_by: 'u1', reopened_at: null, reopened_by: null, reopen_reason: null,
  reopen_requested_at: null, reopen_requested_by: null, reopen_request_reason: null,
}

describe('parseCloseStatus', () => {
  it('reads the month flag, the period id and the season-closed cycles', () => {
    const v = parseCloseStatus({
      farm_business_id: 'f1', month: '2027-03', monthly_closed: true, monthly_close_period_id: 'c1', closed_at: '2027-04-03T01:00:00+00:00',
      season_closed_cycles: [{ crop_cycle_id: '2026-A01-RICE-KOS-TG-0001', close_period_id: 'c4', closed_at: '2027-01-20T01:00:00+00:00' }],
    })
    expect(v).toMatchObject({ month: '2027-03', monthly_closed: true, monthly_close_period_id: 'c1' })
    expect(v.season_closed_cycles).toEqual([{ crop_cycle_id: '2026-A01-RICE-KOS-TG-0001', close_period_id: 'c4', closed_at: '2027-01-20T01:00:00+00:00' }])
  })
  it('an open month has null ids', () => {
    const v = parseCloseStatus({ farm_business_id: 'f1', month: '2027-05', monthly_closed: false, monthly_close_period_id: null, closed_at: null, season_closed_cycles: [] })
    expect(v.monthly_closed).toBe(false)
    expect(v.monthly_close_period_id).toBeNull()
  })
  it('rejects another shape', () => {
    expect(() => parseCloseStatus(null)).toThrow()
    expect(() => parseCloseStatus({ month: '2027-05', monthly_closed: 'no', season_closed_cycles: [] })).toThrow()
    expect(() => parseCloseStatus({ month: '2027-05', monthly_closed: false, season_closed_cycles: 5 })).toThrow()
  })
})

describe('parseReopenList', () => {
  it('reads the waiting requests of GET /close-periods/reopen-requests', () => {
    const v = parseReopenList({
      items: [{ close_period_id: 'c2', close_type: 'MONTHLY_CLOSE', period_year_month: '2027-02', crop_cycle_id: null, requested_by: 'u2', request_reason: '정정', requested_at: '2027-04-05T01:00:00+00:00', closed_at: '2027-03-03T01:00:00+00:00' }],
      total: 1, limit: 100, offset: 0,
    })
    expect(v.items[0]).toMatchObject({ close_period_id: 'c2', period_year_month: '2027-02', requested_by: 'u2', request_reason: '정정' })
    expect(v.total).toBe(1)
  })
  it('rejects another shape', () => {
    expect(() => parseReopenList({ rows: [] })).toThrow()
    expect(() => parseReopenList({ items: [{ close_type: 'MONTHLY_CLOSE' }], total: 1, limit: 1, offset: 0 })).toThrow()
  })
})

describe('parsePeriod / parseCycles / parseFarmType', () => {
  it('reads the close period the POSTs return', () => {
    expect(parsePeriod(period)).toMatchObject({ close_period_id: 'c1', close_type: 'MONTHLY_CLOSE', is_active: true, reopen_requested_at: null })
    expect(() => parsePeriod({ ...period, is_active: 'yes' })).toThrow()
  })
  it('reads crop cycles with their status', () => {
    expect(parseCycles({ items: [{ crop_cycle_id: 'a', status: 'SETTLED' }, { crop_cycle_id: 'b' }] })).toEqual([{ crop_cycle_id: 'a', status: 'SETTLED' }, { crop_cycle_id: 'b', status: '' }])
    expect(() => parseCycles({})).toThrow()
  })
  it('reads the account type', () => {
    expect(parseFarmType({ business_type: 'FARM_STARTUP_PREP' })).toBe('FARM_STARTUP_PREP')
    expect(() => parseFarmType({})).toThrow()
  })
})
