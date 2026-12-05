// @trace FR-WORK-03 FR-WORK-04
// Strict parsing of POST /work-logs/sync (RESULT-WO-204 section 5 A-5 + WO-204c): a body of another shape is an error, never "all synced".
import { describe, expect, it } from 'vitest'
import { parseSyncResponse } from '@/offline/results'

const ok = (extra: Record<string, unknown> = {}) => ({
  results: [{ index: 0, client_temp_id: 'a', status: 'SYNCED', work_log_id: 'w1', sync_status: 'SYNCED', ...extra }],
  summary: { total: 1, synced: 1, duplicate: 0, conflict: 0, error: 0 },
})

describe('parseSyncResponse', () => {
  it('reads the four item statuses', () => {
    const body = {
      results: [
        { index: 0, client_temp_id: 'a', status: 'SYNCED', work_log_id: 'w1' },
        { index: 1, client_temp_id: 'b', status: 'DUPLICATE', work_log_id: 'w2' },
        { index: 2, client_temp_id: 'c', status: 'CONFLICT', work_log_id: 'w3', conflict_fields: ['details'], sync_conflict_data: { details: { local: 'x', server: 'y' } } },
        { index: 3, client_temp_id: 'd', status: 'ERROR', error: { status_code: 409, error_code: 'CLOSED_PERIOD', message: '마감', field_errors: [] } },
      ],
      summary: { total: 4, synced: 1, duplicate: 1, conflict: 1, error: 1 },
    }
    const r = parseSyncResponse(body)
    expect(r.map((x) => x.status)).toEqual(['SYNCED', 'DUPLICATE', 'CONFLICT', 'ERROR'])
    expect(r[2]).toMatchObject({ work_log_id: 'w3', conflict_fields: ['details'], sync_conflict_data: { details: { local: 'x', server: 'y' } } })
    expect(r[3].error).toMatchObject({ status_code: 409, error_code: 'CLOSED_PERIOD' })
  })
  it('keeps the sub-record results', () => {
    const r = parseSyncResponse(ok({ sub_records: { materials: [{ client_temp_id: 'm1', status: 'SYNCED', usage_id: 'u1' }] } }))
    expect(r[0].sub_records?.materials?.[0]).toMatchObject({ client_temp_id: 'm1', status: 'SYNCED' })
  })
  it('rejects other shapes', () => {
    expect(() => parseSyncResponse(null)).toThrow()
    expect(() => parseSyncResponse({})).toThrow()
    expect(() => parseSyncResponse({ results: 'x' })).toThrow()
    expect(() => parseSyncResponse({ results: [{ client_temp_id: 'a', status: 'DONE' }] })).toThrow()
    expect(() => parseSyncResponse({ results: [{ status: 'SYNCED' }] })).toThrow()
    expect(() => parseSyncResponse({ results: [{ client_temp_id: 'a', status: 'SYNCED' }] })).toThrow() // a synced item without id
  })
  it('an ERROR item without an error body still parses (status 500 assumed)', () => {
    const r = parseSyncResponse({ results: [{ client_temp_id: 'a', status: 'ERROR' }] })
    expect(r[0].error?.status_code).toBe(500)
  })
})
