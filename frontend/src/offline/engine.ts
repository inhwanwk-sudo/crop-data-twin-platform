// @trace FR-WORK-03 FR-WORK-04
// Sync engine of the offline outbox (ADR-0018, ADR-0065, ADR-0085, ADR-0148; architecture v1.2 section 8).
//
// Rules (each one is covered by tests/frontend/unit/offline/engine.test.ts):
//  - An entry is sent with its client_temp_id; the server is idempotent (key = user + cycle + work date + work type + client_temp_id),
//    so a resend after a lost answer is DUPLICATE and creates nothing (no duplicate records).
//  - Network errors and 5xx (and 408/429) are retried after 30 s, 2 min, 10 min, then every 15 min. 4xx (validation, scope, closed
//    period ...) are final: SYNC_FAILED with the reason, never retried; the user fixes the input or sends again by hand.
//  - A conflict (same key, other content) is shown as SYNC_FAILED(CONFLICT) and left to the manager review on the PC: the phone never
//    overwrites or resends it (no last-write-wins).
//  - A 401 that survived the client's silent refresh (refresh token gone) stops the run and touches nothing: the local data stays and is
//    sent after the next login.
//  - Photos are a separate queue: uploaded only after their log is on the server; a failed photo never changes the log.
//  - One run at a time; calls that arrive meanwhile are coalesced into one follow-up run.
import { ApiError } from '@/api/errors'
import { backoffMs, isRetryable } from './retry'
import { parseSyncResponse } from './results'
import type { OutboxStore } from './store'
import type { ErrorInfo, FailureKind, OutboxLog, OutboxPhoto, SyncResultItem, Transport } from './types'

export const MAX_BATCH = 100
/** Synced entries stay visible for 3 days ("동기화 완료" list), then they are dropped. */
export const SYNCED_RETENTION_MS = 3 * 86_400_000

export interface EngineDeps {
  store: OutboxStore
  transport: Transport
  now: () => number
  /** app_user_id of the signed-in user, null when nobody is signed in. */
  owner: () => string | null
  onChange?: () => void
}

export interface RunOptions {
  /** Ignore the waiting time of the backoff (network came back, app resumed, "지금 보내기"). */
  force?: boolean
}

export interface RunResult {
  sent: number
  synced: number
  failed: number
  retry: number
  conflicts: number
  photosUploaded: number
  photosFailed: number
  photosRetry: number
  authLost: boolean
  skipped?: 'no-owner'
}

const emptyResult = (): RunResult => ({ sent: 0, synced: 0, failed: 0, retry: 0, conflicts: 0, photosUploaded: 0, photosFailed: 0, photosRetry: 0, authLost: false })

/** What a thrown transport error says: ApiError carries the status (0 = no network); anything else is treated as "no network". */
function errorInfoOf(e: unknown): ErrorInfo {
  if (e instanceof ApiError) return { status_code: e.status, error_code: e.errorCode, message: e.message, field_errors: e.fieldErrors }
  const x = e as { status?: unknown; errorCode?: unknown; message?: unknown } | null
  return {
    status_code: typeof x?.status === 'number' ? x.status : 0,
    error_code: typeof x?.errorCode === 'string' ? x.errorCode : 'NETWORK_ERROR',
    message: typeof x?.message === 'string' ? x.message : '',
    field_errors: [],
  }
}

export function failureKindOf(status: number, code: string): FailureKind {
  if (status === 409 && code === 'CLOSED_PERIOD') return 'CLOSED_PERIOD'
  if (status === 403) return 'FORBIDDEN'
  if (status === 400 || status === 422) return 'VALIDATION'
  return 'REJECTED'
}

const chunks = <T>(a: T[], n: number): T[][] => {
  const out: T[][] = []
  for (let i = 0; i < a.length; i += n) out.push(a.slice(i, i + n))
  return out
}

export class SyncEngine {
  private current: Promise<RunResult> | null = null
  private follow: Promise<RunResult> | null = null
  private followForce = false

  constructor(private readonly deps: EngineDeps) {}

  private changed(): void {
    this.deps.onChange?.()
  }

  /** Saves a new or edited entry (as given: the caller sets the state) with its newly attached photos. Existing photos of the entry stay. */
  async save(log: OutboxLog, photos: OutboxPhoto[] = []): Promise<void> {
    await this.deps.store.putLog(log)
    for (const p of photos) await this.deps.store.putPhoto(p)
    this.changed()
  }

  /** "다시 보내기": the same payload (same client_temp_id) goes again; a conflict is never resent from the phone. */
  async resend(id: string): Promise<void> {
    const log = await this.deps.store.getLog(id)
    if (!log) throw new Error('outbox entry not found')
    if (log.failure_kind === 'CONFLICT') throw new Error('a conflict is resolved by a manager, not by sending again')
    if (log.status !== 'SYNC_FAILED') throw new Error('only a failed entry can be sent again')
    await this.deps.store.putLog({ ...log, status: 'SYNC_PENDING', failure_kind: null, last_error: null, attempts: 0, next_attempt_at: null })
    this.changed()
  }

  /** "사진 다시 보내기": a failed photo goes back to the queue (its Blob is still stored). */
  async resendPhoto(photoId: string): Promise<void> {
    const p = await this.deps.store.getPhoto(photoId)
    if (!p || p.blob === null) throw new Error('photo not found')
    await this.deps.store.putPhoto({ ...p, status: 'QUEUED', attempts: 0, next_attempt_at: null, last_error: null })
    this.changed()
  }

  /** Removes a finished entry (synced, or a conflict the manager has resolved) and its photo records from the phone. */
  async dismiss(id: string): Promise<void> {
    for (const p of await this.deps.store.listPhotosOfLog(id)) await this.deps.store.deletePhoto(p.photo_id)
    await this.deps.store.deleteLog(id)
    this.changed()
  }

  /** Runs one sync pass now. Concurrent calls are serialised; calls that arrive during a run share one follow-up run. */
  runOnce(opts: RunOptions = {}): Promise<RunResult> {
    if (!this.current) {
      const p: Promise<RunResult> = this.execute(opts).finally(() => {
        if (this.current === p) this.current = null
      })
      this.current = p
      return p
    }
    this.followForce ||= opts.force === true
    if (!this.follow) {
      const next = (): Promise<RunResult> => {
        const force = this.followForce
        this.follow = null
        this.followForce = false
        return this.runOnce({ force })
      }
      this.follow = this.current.then(next, next)
    }
    return this.follow
  }

  private async execute(opts: RunOptions): Promise<RunResult> {
    const result = emptyResult()
    const owner = this.deps.owner()
    if (!owner) return { ...result, skipped: 'no-owner' }
    const force = opts.force === true
    await this.purge(owner)

    const due = (await this.deps.store.listLogs(owner))
      .filter((l) => (l.status === 'LOCAL_SAVED' || l.status === 'SYNC_PENDING') && (force || l.next_attempt_at === null || l.next_attempt_at <= this.deps.now()))
      .sort((a, b) => a.created_at - b.created_at)
    for (const batch of chunks(due, MAX_BATCH)) {
      const stop = await this.sendBatch(batch, result)
      if (stop) break
    }
    if (!result.authLost) await this.uploadPhotos(owner, force, result)
    this.changed()
    return result
  }

  /** @returns true when the run must stop (session lost or no network). */
  private async sendBatch(batch: OutboxLog[], result: RunResult): Promise<boolean> {
    const { store } = this.deps
    const t = this.deps.now()
    for (const l of batch) {
      l.status = 'SYNC_PENDING'
      l.last_attempt_at = t
      await store.putLog(l)
    }
    this.changed()
    result.sent += batch.length
    let body: unknown
    try {
      body = await this.deps.transport.syncBatch(batch.map((l) => l.payload))
    } catch (e) {
      const info = errorInfoOf(e)
      if (info.status_code === 401) {
        result.authLost = true // the entries stay as they are
        return true
      }
      if (isRetryable(info.status_code)) {
        for (const l of batch) await this.markRetry(l, info, result)
        return true
      }
      for (const l of batch) await this.markFailed(l, info, result)
      return false
    }
    let items: SyncResultItem[]
    try {
      items = parseSyncResponse(body)
    } catch {
      const info: ErrorInfo = { status_code: 502, error_code: 'UNREADABLE_RESPONSE', message: '서버 응답을 읽을 수 없습니다', field_errors: [] }
      for (const l of batch) await this.markRetry(l, info, result)
      return true
    }
    const byId = new Map(items.map((i) => [i.client_temp_id, i]))
    for (const l of batch) {
      const item = byId.get(l.client_temp_id)
      if (!item) {
        await this.markRetry(l, { status_code: 502, error_code: 'MISSING_RESULT', message: '서버 응답에 결과가 없습니다', field_errors: [] }, result)
      } else if (item.status === 'SYNCED' || item.status === 'DUPLICATE') {
        await store.putLog({ ...l, status: 'SYNCED', failure_kind: null, last_error: null, conflict: null, next_attempt_at: null, work_log_id: item.work_log_id, synced_at: this.deps.now() })
        result.synced += 1
      } else if (item.status === 'CONFLICT') {
        await store.putLog({
          ...l,
          status: 'SYNC_FAILED',
          failure_kind: 'CONFLICT',
          last_error: null,
          next_attempt_at: null,
          work_log_id: item.work_log_id,
          conflict: { work_log_id: item.work_log_id, fields: item.conflict_fields, data: item.sync_conflict_data ?? {} },
        })
        result.conflicts += 1
      } else if (item.error && isRetryable(item.error.status_code)) {
        await this.markRetry(l, item.error, result)
      } else {
        await this.markFailed(l, item.error ?? { status_code: 400, error_code: 'UNKNOWN', message: '', field_errors: [] }, result)
      }
    }
    this.changed()
    return false
  }

  private async markRetry(l: OutboxLog, info: ErrorInfo, result: RunResult): Promise<void> {
    const attempts = l.attempts + 1
    await this.deps.store.putLog({ ...l, status: 'SYNC_PENDING', attempts, next_attempt_at: this.deps.now() + backoffMs(attempts), last_error: info })
    result.retry += 1
  }

  private async markFailed(l: OutboxLog, info: ErrorInfo, result: RunResult): Promise<void> {
    await this.deps.store.putLog({ ...l, status: 'SYNC_FAILED', failure_kind: failureKindOf(info.status_code, info.error_code), next_attempt_at: null, last_error: info })
    result.failed += 1
  }

  private async uploadPhotos(owner: string, force: boolean, result: RunResult): Promise<void> {
    const { store } = this.deps
    const logs = new Map((await store.listLogs(owner)).map((l) => [l.client_temp_id, l]))
    const photos = (await store.listPhotos(owner))
      .filter((p) => (p.status === 'QUEUED' || p.status === 'UPLOADING') && (force || p.next_attempt_at === null || p.next_attempt_at <= this.deps.now()))
      .sort((a, b) => a.created_at - b.created_at)
    for (const p of photos) {
      const log = logs.get(p.log_client_temp_id)
      if (!log || log.status !== 'SYNCED' || !log.work_log_id || p.blob === null) continue // needs the server id; a conflict holds its photos
      await store.putPhoto({ ...p, status: 'UPLOADING', work_log_id: log.work_log_id })
      try {
        await this.deps.transport.uploadPhoto(log.work_log_id, p)
        await store.putPhoto({ ...p, status: 'DONE', blob: null, work_log_id: log.work_log_id, next_attempt_at: null, last_error: null })
        result.photosUploaded += 1
      } catch (e) {
        const info = errorInfoOf(e)
        if (info.status_code === 401) {
          await store.putPhoto({ ...p, status: 'QUEUED', work_log_id: log.work_log_id })
          result.authLost = true
          break
        }
        if (isRetryable(info.status_code)) {
          const attempts = p.attempts + 1
          await store.putPhoto({ ...p, status: 'QUEUED', attempts, next_attempt_at: this.deps.now() + backoffMs(attempts), last_error: info, work_log_id: log.work_log_id })
          result.photosRetry += 1
        } else {
          await store.putPhoto({ ...p, status: 'FAILED', next_attempt_at: null, last_error: info, work_log_id: log.work_log_id })
          result.photosFailed += 1
        }
      }
      this.changed()
    }
  }

  /** Synced entries older than 3 days (and without photos still waiting) leave the phone. Failed and conflicting entries never do. */
  private async purge(owner: string): Promise<void> {
    const { store } = this.deps
    const limit = this.deps.now() - SYNCED_RETENTION_MS
    for (const l of await store.listLogs(owner)) {
      if (l.status !== 'SYNCED' || l.synced_at === null || l.synced_at > limit) continue
      const photos = await store.listPhotosOfLog(l.client_temp_id)
      if (photos.some((p: OutboxPhoto) => p.status === 'QUEUED' || p.status === 'UPLOADING')) continue
      for (const p of photos) await store.deletePhoto(p.photo_id)
      await store.deleteLog(l.client_temp_id)
    }
  }
}
