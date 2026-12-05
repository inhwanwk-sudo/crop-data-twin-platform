// @trace FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10
// Strict parsing of the work-log API responses (API spec Core v1.26 section 5; RESULT-WO-203/209/210): another shape is an error, not "empty".
import { describe, expect, it } from 'vitest'
import { parseCascadeResult, parseCycles, parseHistory, parseLog, parseLogs, parsePhoto, parsePhotos } from '@/features/work_log_admin/types'

const row = {
  work_log_id: 'l1', crop_cycle_id: 'C1', work_plan_id: 'p1', work_code_id: 'w1', work_code: 'W-SEED', work_name: '파종', user_id: 'u1', log_date: '2027-05-09',
  is_exception_work: false, category: null, details: '메모', actual_qty: 10, actual_unit: 'kg', sync_status: 'SYNCED', sync_conflict_data: null,
  out_of_plan: false, updated_at: '2027-05-09T01:00:00+00:00', cancelled_at: null, cancel_reason: null, client_temp_id: 'x', created_at: 'c', created_by: 'u1',
  plan_comparison: { work_plan_id: 'p1', plan_status: 'COMPLETED', planned_date: '2027-05-09', target_quantity: 20, target_unit: 'kg', actual_log_count: 1, comparable_log_count: 1, actual_total_qty: 10, diff_qty: -10, achievement_pct: 50 },
}

describe('parseLog / parseLogs', () => {
  it('maps the columns and the plan comparison', () => {
    const l = parseLog(row)
    expect(l.work_log_id).toBe('l1')
    expect(l.work_name).toBe('파종')
    expect(l.actual_qty).toBe(10)
    expect(l.plan_comparison?.achievement_pct).toBe(50)
    expect(l.sync_conflict_data).toBeNull()
    expect(l.cancelled_at).toBeNull()
  })
  it('keeps the conflict data as {field: {local, server}}', () => {
    const l = parseLog({ ...row, sync_status: 'SYNC_FAILED', sync_conflict_data: { details: { local: 'a', server: 'b' } } })
    expect(l.sync_conflict_data).toEqual({ details: { local: 'a', server: 'b' } })
  })
  it('a list reads {items: []}; anything else is an error', () => {
    expect(parseLogs({ items: [row] })).toHaveLength(1)
    expect(parseLogs({ items: [] })).toEqual([])
    expect(() => parseLogs({ rows: [] })).toThrow()
    expect(() => parseLog({ ...row, work_log_id: undefined })).toThrow()
    expect(() => parseLog({ ...row, sync_status: 7 })).toThrow()
    expect(() => parseLog(null)).toThrow()
  })
})

describe('parseHistory', () => {
  const h = { history_id: 'h1', work_log_id: 'l1', changed_field: 'details', before_value: 'a', after_value: 'b', change_reason: '오기', changed_by: 'u1', changed_at: '2027-05-10T00:00:00+00:00' }
  it('reads the six display fields', () => {
    expect(parseHistory({ items: [h] })[0]).toMatchObject({ changed_field: 'details', before_value: 'a', after_value: 'b', change_reason: '오기', changed_by: 'u1' })
    expect(parseHistory({ items: [{ ...h, before_value: null, changed_by: null }] })[0].before_value).toBeNull()
  })
  it('rejects a row without a reason or field', () => {
    expect(() => parseHistory({ items: [{ ...h, change_reason: undefined }] })).toThrow()
    expect(() => parseHistory({ items: [{ ...h, changed_field: 3 }] })).toThrow()
    expect(() => parseHistory([])).toThrow()
  })
})

describe('photos, cycles, cancel result', () => {
  const p = { file_id: 'f1', work_log_id: 'l1', description: '논두렁', upload_channel: 'PC', created_at: '2027-05-09T01:00:00+00:00', created_by: 'u1' }
  it('photo list: file_id is the only handle, no path is read', () => {
    const [x] = parsePhotos({ items: [p] })
    expect(x.file_id).toBe('f1')
    expect(x.upload_channel).toBe('PC')
    expect(Object.keys(x)).not.toContain('file_url')
    expect(parsePhoto({ ...p, cancelled_at: '2027-05-10T00:00:00+00:00', cancel_reason: '흐림' }).file_id).toBe('f1')
    expect(() => parsePhotos({ items: [{ ...p, upload_channel: 'WEB' }] })).toThrow()
    expect(() => parsePhoto({ ...p, file_id: '' })).toThrow()
  })
  it('crop cycles', () => {
    expect(parseCycles({ items: [{ crop_cycle_id: 'C1', field_id: 'f', status: 'CLOSED' }] })).toEqual([{ crop_cycle_id: 'C1', field_id: 'f', status: 'CLOSED' }])
  })
  it('cancel result = the log plus the cascade counts', () => {
    const r = parseCascadeResult({ ...row, cancelled_at: '2027-05-10T00:00:00+00:00', cancel_reason: '중복', cascade: { materials: 1, labor: 2, equipment: 0, photos: 3, plan_reverted: true } })
    expect(r.log.cancelled_at).toBe('2027-05-10T00:00:00+00:00')
    expect(r.cascade).toEqual({ materials: 1, labor: 2, equipment: 0, photos: 3, plan_reverted: true })
    expect(() => parseCascadeResult({ ...row })).toThrow()
  })
})
