// @trace FR-WORK-03 FR-WORK-04
// The sync engine of the offline outbox (ADR-0018/0085, architecture v1.2 section 8), tested with an in-memory store and a fake
// transport: idempotent resend (same client_temp_id), no retry of 4xx, exponential backoff of network/5xx, conflicts never resolved
// on the client, local data kept when the session is lost, photos as a separate queue after the log is on the server.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api'
import { SyncEngine } from '@/offline/engine'
import { MemoryStore } from '@/offline/store'
import type { OutboxLog, OutboxPhoto, Transport, WorkLogPayload } from '@/offline/types'

const OWNER = 'user-1'
const CYCLE = '2027-A01-RICE-KOS-TG-0001'
let clock = 1_000_000

function mkLog(id: string, over: Partial<OutboxLog> = {}): OutboxLog {
  const payload: WorkLogPayload = { client_temp_id: id, crop_cycle_id: CYCLE, work_code_id: 'wc1', log_date: '2027-05-10', is_exception_work: false, complete_plan: false }
  return {
    client_temp_id: id, owner: OWNER, status: 'LOCAL_SAVED', failure_kind: null, payload, display: { cycle: CYCLE, work_name: '파종' },
    created_at: clock, updated_at: clock, attempts: 0, next_attempt_at: null, last_attempt_at: null, last_error: null, work_log_id: null, conflict: null, synced_at: null, ...over,
  }
}
const photo = (id: string, log: string, over: Partial<OutboxPhoto> = {}): OutboxPhoto => ({
  photo_id: id, owner: OWNER, log_client_temp_id: log, blob: new Blob(['x']), name: id + '.jpg', type: 'image/jpeg', size: 1, status: 'QUEUED', attempts: 0, next_attempt_at: null, last_error: null, work_log_id: null, created_at: clock, ...over,
})
const synced = (id: string, wl = 'wl-' + id) => ({ index: 0, client_temp_id: id, status: 'SYNCED', work_log_id: wl, sync_status: 'SYNCED' })
const body = (...results: unknown[]) => ({ results, summary: { total: results.length, synced: 0, duplicate: 0, conflict: 0, error: 0 } })

let store: MemoryStore
let syncBatch: ReturnType<typeof vi.fn>
let uploadPhoto: ReturnType<typeof vi.fn>
let owner: string | null
let engine: SyncEngine

beforeEach(() => {
  clock = 1_000_000
  store = new MemoryStore()
  syncBatch = vi.fn()
  uploadPhoto = vi.fn(async () => undefined)
  owner = OWNER
  engine = new SyncEngine({ store, transport: { syncBatch: syncBatch as unknown as Transport['syncBatch'], uploadPhoto: uploadPhoto as unknown as Transport['uploadPhoto'] }, now: () => clock, owner: () => owner })
})

describe('success paths', () => {
  it('SYNCED and DUPLICATE both end as SYNCED with the server id (a resend is harmless)', async () => {
    await engine.save(mkLog('a'))
    await engine.save(mkLog('b'))
    syncBatch.mockResolvedValue(body(synced('a'), { index: 1, client_temp_id: 'b', status: 'DUPLICATE', work_log_id: 'wl-b' }))
    const r = await engine.runOnce()
    expect(r.synced).toBe(2)
    const a = (await store.getLog('a'))!
    expect(a).toMatchObject({ status: 'SYNCED', work_log_id: 'wl-a', last_error: null, failure_kind: null })
    expect((await store.getLog('b'))!.status).toBe('SYNCED')
  })
  it('sends the saved payload with its client_temp_id and nothing else', async () => {
    const l = mkLog('a')
    l.payload.materials = [{ client_temp_id: 'm1', material_type: 'FERTILIZER', material_name: '요소', quantity: 2, unit: 'kg', unit_price_type: 'STANDARD' }]
    await engine.save(l)
    syncBatch.mockResolvedValue(body(synced('a')))
    await engine.runOnce()
    expect(syncBatch).toHaveBeenCalledTimes(1)
    expect(syncBatch.mock.calls[0][0]).toEqual([l.payload])
  })
  it("does nothing without a signed-in owner and never touches another user's entries", async () => {
    await engine.save(mkLog('mine'))
    await engine.save(mkLog('theirs', { owner: 'someone-else' }))
    owner = null
    expect((await engine.runOnce()).skipped).toBe('no-owner')
    owner = OWNER
    syncBatch.mockResolvedValue(body(synced('mine')))
    await engine.runOnce()
    expect(syncBatch.mock.calls[0][0].map((p: WorkLogPayload) => p.client_temp_id)).toEqual(['mine'])
    expect((await store.getLog('theirs'))!.status).toBe('LOCAL_SAVED')
  })
  it('sends at most 100 items per request', async () => {
    for (let i = 0; i < 230; i++) await engine.save(mkLog('i' + String(i).padStart(3, '0'), { created_at: clock + i }))
    syncBatch.mockImplementation(async (items: WorkLogPayload[]) => body(...items.map((p) => synced(p.client_temp_id))))
    await engine.runOnce()
    expect(syncBatch.mock.calls.map((c) => c[0].length)).toEqual([100, 100, 30])
  })
  it('concurrent runs share one request (single flight)', async () => {
    await engine.save(mkLog('a'))
    let release: (v: unknown) => void = () => undefined
    syncBatch.mockReturnValue(new Promise((res) => (release = res)))
    const p1 = engine.runOnce()
    const p2 = engine.runOnce()
    release(body(synced('a')))
    await Promise.all([p1, p2])
    expect(syncBatch).toHaveBeenCalledTimes(1)
  })
})

describe('4xx item errors are not retried (ADR-0085)', () => {
  const err = (status: number, code: string) => ({ index: 0, client_temp_id: 'a', status: 'ERROR', error: { status_code: status, error_code: code, message: '사유', field_errors: [{ field: 'actual_qty', code: 'ge', message: '0 이상' }] } })
  it('400 validation -> SYNC_FAILED with the reason and the field errors; a later run does not send it again', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockResolvedValue(body(err(400, 'VALIDATION_FAILED')))
    await engine.runOnce()
    const a = (await store.getLog('a'))!
    expect(a).toMatchObject({ status: 'SYNC_FAILED', failure_kind: 'VALIDATION', next_attempt_at: null })
    expect(a.last_error?.field_errors[0].field).toBe('actual_qty')
    clock += 3_600_000
    await engine.runOnce({ force: true })
    expect(syncBatch).toHaveBeenCalledTimes(1)
  })
  it('409 CLOSED_PERIOD and 403 are failures of their own kind (guide to the reopen request / scope)', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockResolvedValue(body(err(409, 'CLOSED_PERIOD')))
    await engine.runOnce()
    expect((await store.getLog('a'))!.failure_kind).toBe('CLOSED_PERIOD')
    await engine.save(mkLog('b'))
    syncBatch.mockResolvedValue(body({ ...err(403, 'PERMISSION_DENIED'), client_temp_id: 'b' }))
    await engine.runOnce()
    expect((await store.getLog('b'))!.failure_kind).toBe('FORBIDDEN')
  })
  it('one failing item does not stop the others', async () => {
    await engine.save(mkLog('a', { created_at: 1 }))
    await engine.save(mkLog('b', { created_at: 2 }))
    syncBatch.mockResolvedValue(body(err(400, 'VALIDATION_FAILED'), { ...synced('b'), index: 1 }))
    await engine.runOnce()
    expect((await store.getLog('a'))!.status).toBe('SYNC_FAILED')
    expect((await store.getLog('b'))!.status).toBe('SYNCED')
  })
  it('a whole-request 400/403 fails every item of the batch without retry', async () => {
    await engine.save(mkLog('a'))
    await engine.save(mkLog('b'))
    syncBatch.mockRejectedValue(new ApiError(403, 'PERMISSION_DENIED', '권한 없음', [], null))
    await engine.runOnce()
    for (const id of ['a', 'b']) expect(await store.getLog(id)).toMatchObject({ status: 'SYNC_FAILED', failure_kind: 'FORBIDDEN' })
    await engine.runOnce({ force: true })
    expect(syncBatch).toHaveBeenCalledTimes(1)
  })
  it('"다시 보내기" sends the same payload (same client_temp_id) again', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockResolvedValueOnce(body(err(409, 'CLOSED_PERIOD')))
    await engine.runOnce()
    syncBatch.mockResolvedValueOnce(body(synced('a')))
    await engine.resend('a')
    await engine.runOnce({ force: true })
    expect(syncBatch).toHaveBeenCalledTimes(2)
    expect(syncBatch.mock.calls[1][0][0].client_temp_id).toBe('a')
    expect((await store.getLog('a'))!.status).toBe('SYNCED')
  })
})

describe('network errors and 5xx back off exponentially', () => {
  it('30 s, 2 min, 10 min, 15 min, 15 min; entries stay SYNC_PENDING and keep their data', async () => {
    const l = mkLog('a')
    l.payload.details = '논두렁 정리'
    await engine.save(l)
    syncBatch.mockRejectedValue(new ApiError(0, 'NETWORK_ERROR', '', [], null))
    const waits: number[] = []
    for (let i = 0; i < 5; i++) {
      await engine.runOnce({ force: true })
      const a = (await store.getLog('a'))!
      expect(a.status).toBe('SYNC_PENDING')
      expect(a.payload.details).toBe('논두렁 정리')
      waits.push(a.next_attempt_at! - clock)
    }
    expect(waits).toEqual([30_000, 120_000, 600_000, 900_000, 900_000])
  })
  it('a normal run waits for the due time; a forced run (network back, app resumed) does not', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockRejectedValueOnce(new ApiError(503, 'SERVICE_UNAVAILABLE', '', [], null))
    await engine.runOnce()
    expect(syncBatch).toHaveBeenCalledTimes(1)
    clock += 29_000
    syncBatch.mockResolvedValue(body(synced('a')))
    expect((await engine.runOnce()).sent).toBe(0)
    clock += 2_000
    expect((await engine.runOnce()).sent).toBe(1)
    expect((await store.getLog('a'))!.status).toBe('SYNCED')
  })
  it('a forced run sends a waiting entry at once', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockRejectedValueOnce(new ApiError(0, 'NETWORK_ERROR', '', [], null))
    await engine.runOnce()
    syncBatch.mockResolvedValue(body(synced('a')))
    expect((await engine.runOnce({ force: true })).synced).toBe(1)
  })
  it('an item answered with 5xx is retried, not failed', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockResolvedValue(body({ index: 0, client_temp_id: 'a', status: 'ERROR', error: { status_code: 500, error_code: 'INTERNAL_ERROR', message: '', field_errors: [] } }))
    await engine.runOnce()
    expect(await store.getLog('a')).toMatchObject({ status: 'SYNC_PENDING', attempts: 1 })
  })
  it('an unreadable answer is treated as a failed delivery (retry), never as success', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockResolvedValue({ unexpected: true })
    await engine.runOnce()
    expect((await store.getLog('a'))!.status).toBe('SYNC_PENDING')
  })
  it('an item missing from the answer is retried', async () => {
    await engine.save(mkLog('a'))
    await engine.save(mkLog('b'))
    syncBatch.mockResolvedValue(body(synced('a')))
    await engine.runOnce()
    expect((await store.getLog('b'))!.status).toBe('SYNC_PENDING')
  })
})

describe('conflicts are never resolved on the client', () => {
  it('CONFLICT -> SYNC_FAILED(CONFLICT) with the local/server values; not retried, not overwritten', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockResolvedValue(body({ index: 0, client_temp_id: 'a', status: 'CONFLICT', work_log_id: 'wl-a', conflict_fields: ['details'], sync_conflict_data: { details: { local: '내 메모', server: '서버 메모' } } }))
    await engine.runOnce()
    const a = (await store.getLog('a'))!
    expect(a).toMatchObject({ status: 'SYNC_FAILED', failure_kind: 'CONFLICT', work_log_id: 'wl-a', next_attempt_at: null })
    expect(a.conflict?.data.details).toEqual({ local: '내 메모', server: '서버 메모' })
    await engine.runOnce({ force: true })
    expect(syncBatch).toHaveBeenCalledTimes(1)
    await expect(engine.resend('a')).rejects.toThrow() // a conflict is resolved by a manager, not by sending again
  })
})

describe('session lost (refresh token expired)', () => {
  it('a 401 stops the run, keeps every local entry untouched and reports authLost', async () => {
    await engine.save(mkLog('a'))
    syncBatch.mockRejectedValue(new ApiError(401, 'AUTH_REQUIRED', '', [], null))
    const r = await engine.runOnce()
    expect(r.authLost).toBe(true)
    expect(await store.getLog('a')).toMatchObject({ status: 'SYNC_PENDING', attempts: 0, last_error: null })
    syncBatch.mockResolvedValue(body(synced('a')))
    await engine.runOnce({ force: true }) // after logging in again
    expect((await store.getLog('a'))!.status).toBe('SYNCED')
  })
})

describe('photo queue (separate from the log queue)', () => {
  it('uploads after the log is on the server and drops the blob', async () => {
    await engine.save(mkLog('a'), [photo('p1', 'a'), photo('p2', 'a')])
    syncBatch.mockResolvedValue(body(synced('a')))
    const r = await engine.runOnce()
    expect(r.photosUploaded).toBe(2)
    expect(uploadPhoto.mock.calls.map((c) => c[0])).toEqual(['wl-a', 'wl-a'])
    const p = (await store.getPhoto('p1'))!
    expect(p).toMatchObject({ status: 'DONE', work_log_id: 'wl-a', blob: null })
  })
  it('does not upload while the log is still local (a photo needs the server id)', async () => {
    await engine.save(mkLog('a'), [photo('p1', 'a')])
    syncBatch.mockRejectedValue(new ApiError(0, 'NETWORK_ERROR', '', [], null))
    await engine.runOnce()
    expect(uploadPhoto).not.toHaveBeenCalled()
    expect((await store.getPhoto('p1'))!.status).toBe('QUEUED')
  })
  it('a failed upload does not touch the log (already SYNCED) and is retried with backoff; a 4xx is a final failure', async () => {
    await engine.save(mkLog('a'), [photo('p1', 'a'), photo('p2', 'a')])
    syncBatch.mockResolvedValue(body(synced('a')))
    uploadPhoto.mockImplementation(async (_id: string, p: OutboxPhoto) => {
      throw p.photo_id === 'p1' ? new ApiError(0, 'NETWORK_ERROR', '', [], null) : new ApiError(415, 'UNSUPPORTED_MEDIA_TYPE', '형식', [], null)
    })
    await engine.runOnce()
    expect((await store.getLog('a'))!.status).toBe('SYNCED')
    expect(await store.getPhoto('p1')).toMatchObject({ status: 'QUEUED', attempts: 1, next_attempt_at: clock + 30_000 })
    expect((await store.getPhoto('p1'))!.blob).not.toBeNull()
    expect(await store.getPhoto('p2')).toMatchObject({ status: 'FAILED' })
    uploadPhoto.mockClear()
    await engine.runOnce() // p1 not due yet, p2 final
    expect(uploadPhoto).not.toHaveBeenCalled()
    clock += 31_000
    uploadPhoto.mockResolvedValue(undefined)
    await engine.runOnce()
    expect((await store.getPhoto('p1'))!.status).toBe('DONE')
    expect((await store.getPhoto('p2'))!.status).toBe('FAILED')
  })
  it('photos of a conflicting log are held (the server record is under review)', async () => {
    await engine.save(mkLog('a'), [photo('p1', 'a')])
    syncBatch.mockResolvedValue(body({ index: 0, client_temp_id: 'a', status: 'CONFLICT', work_log_id: 'wl-a', conflict_fields: ['details'], sync_conflict_data: {} }))
    await engine.runOnce()
    await engine.runOnce({ force: true })
    expect(uploadPhoto).not.toHaveBeenCalled()
    expect((await store.getPhoto('p1'))!.status).toBe('QUEUED')
  })
  it('a retry of the photo queue alone does not resend the synced log', async () => {
    await engine.save(mkLog('a'), [photo('p1', 'a')])
    syncBatch.mockResolvedValue(body(synced('a')))
    uploadPhoto.mockRejectedValueOnce(new ApiError(502, 'BAD_GATEWAY', '', [], null))
    await engine.runOnce()
    clock += 31_000
    await engine.runOnce()
    expect(syncBatch).toHaveBeenCalledTimes(1)
    expect((await store.getPhoto('p1'))!.status).toBe('DONE')
  })
  it('a 401 during an upload stops the run and keeps the photo', async () => {
    await engine.save(mkLog('a'), [photo('p1', 'a')])
    syncBatch.mockResolvedValue(body(synced('a')))
    uploadPhoto.mockRejectedValue(new ApiError(401, 'AUTH_REQUIRED', '', [], null))
    const r = await engine.runOnce()
    expect(r.authLost).toBe(true)
    expect(await store.getPhoto('p1')).toMatchObject({ status: 'QUEUED', attempts: 0 })
  })
})

describe('housekeeping', () => {
  it('synced entries are dropped after 3 days; failed ones never', async () => {
    await engine.save(mkLog('old', { status: 'SYNCED', synced_at: clock - 4 * 86_400_000, work_log_id: 'w' }))
    await engine.save(mkLog('new', { status: 'SYNCED', synced_at: clock - 1000, work_log_id: 'w2' }))
    await engine.save(mkLog('bad', { status: 'SYNC_FAILED', failure_kind: 'VALIDATION', created_at: clock - 9 * 86_400_000 }))
    await engine.runOnce()
    expect(await store.getLog('old')).toBeUndefined()
    expect(await store.getLog('new')).toBeDefined()
    expect(await store.getLog('bad')).toBeDefined()
  })
  it('saving an edited entry keeps its id, resets the state and keeps its queued photos', async () => {
    await engine.save(mkLog('a', { status: 'SYNC_FAILED', failure_kind: 'VALIDATION', attempts: 1 }), [photo('p1', 'a')])
    await engine.save(mkLog('a', { payload: { ...mkLog('a').payload, details: '수정' } }))
    expect(await store.getLog('a')).toMatchObject({ status: 'LOCAL_SAVED', failure_kind: null, attempts: 0 })
    expect((await store.listPhotosOfLog('a')).length).toBe(1)
  })
  it('dismiss removes a synced entry and its photo records', async () => {
    await engine.save(mkLog('a', { status: 'SYNCED', work_log_id: 'w', synced_at: clock }), [photo('p1', 'a', { status: 'DONE', blob: null })])
    await engine.dismiss('a')
    expect(await store.getLog('a')).toBeUndefined()
    expect(await store.getPhoto('p1')).toBeUndefined()
  })
})
