// @trace FR-WORK-01 FR-WORK-03 FR-WORK-04
// Application-side wiring of the outbox: one engine on the IndexedDB store (or an in-memory one where IndexedDB does not exist),
// a reactive view of the entries for the screens, and the "save" operation of SCR-WORK-M-01.
// The signed-in user (app_user_id from /auth/me) owns the entries: another user on the same phone never sees or sends them.
import { reactive } from 'vue'
import { newIdempotencyKey } from '@/api'
import { useAccessStore } from '@/shell/access'
import { useAuthStore } from '@/stores/auth'
import { SyncEngine, type RunResult } from './engine'
import { createIdbStore, isIndexedDbAvailable } from './idbStore'
import { MemoryStore, type OutboxStore } from './store'
import { apiTransport } from './transport'
import type { DisplayInfo, OutboxLog, OutboxPhoto, WorkLogPayload } from './types'

export const outbox = reactive({
  logs: [] as OutboxLog[],
  photos: [] as OutboxPhoto[],
  online: typeof navigator === 'undefined' ? true : navigator.onLine,
  syncing: false,
  /** The last run found the refresh token gone: the entries wait for the next login. */
  authLost: false,
})

let store: OutboxStore | null = null
let engine: SyncEngine | null = null

export function getStore(): OutboxStore {
  return (store ??= isIndexedDbAvailable() ? createIdbStore() : new MemoryStore())
}

/** app_user_id of the signed-in user once /auth/me has answered; null before that or after logout. */
export function currentOwner(): string | null {
  const auth = useAuthStore()
  if (!auth.isAuthenticated) return null
  return useAccessStore().me?.user.app_user_id ?? null
}

export function getEngine(): SyncEngine {
  return (engine ??= new SyncEngine({ store: getStore(), transport: apiTransport, now: () => Date.now(), owner: currentOwner, onChange: () => void refreshOutbox() }))
}

let refreshing = false
let again = false
/** Reloads the reactive view from the store (entries newest first). */
export async function refreshOutbox(): Promise<void> {
  if (refreshing) {
    again = true
    return
  }
  refreshing = true
  try {
    do {
      again = false
      const owner = currentOwner()
      if (!owner) {
        outbox.logs = []
        outbox.photos = []
      } else {
        const s = getStore()
        outbox.logs = (await s.listLogs(owner)).sort((a, b) => b.created_at - a.created_at)
        outbox.photos = await s.listPhotos(owner)
      }
    } while (again)
  } finally {
    refreshing = false
  }
}

/** One sync pass. Offline = nothing to do (the entries wait); `force` ignores the backoff waiting time. */
export async function syncNow(force = false): Promise<RunResult | null> {
  if (!currentOwner()) return null
  if (typeof navigator !== 'undefined' && !navigator.onLine) return null
  outbox.syncing = true
  try {
    const r = await getEngine().runOnce({ force })
    outbox.authLost = r.authLost
    return r
  } finally {
    outbox.syncing = false
    await refreshOutbox()
  }
}

export interface SaveArgs {
  payload: WorkLogPayload
  display: DisplayInfo
  newPhotos: File[]
  /** The entry being edited (same client_temp_id, so the server still recognises it). */
  existing?: OutboxLog | null
  removedPhotoIds?: string[]
}

/**
 * Saves the entry in IndexedDB FIRST (the input is safe even if the next step fails), then tries to send it at once when online.
 * Returns the entry as it is after that attempt: SYNCED, queued (LOCAL_SAVED / SYNC_PENDING), SYNC_FAILED or a conflict.
 */
export async function saveWorkLog(args: SaveArgs): Promise<OutboxLog> {
  const owner = currentOwner()
  if (!owner) throw new Error('not signed in')
  const now = Date.now()
  const id = args.payload.client_temp_id
  const base = args.existing ?? null
  const log: OutboxLog = {
    client_temp_id: id,
    owner,
    status: 'LOCAL_SAVED',
    failure_kind: null,
    payload: args.payload,
    display: args.display,
    created_at: base?.created_at ?? now,
    updated_at: now,
    attempts: 0,
    next_attempt_at: null,
    last_attempt_at: null,
    last_error: null,
    work_log_id: null,
    conflict: null,
    synced_at: null,
  }
  const photos: OutboxPhoto[] = args.newPhotos.map((f) => ({
    photo_id: newIdempotencyKey(),
    owner,
    log_client_temp_id: id,
    blob: f,
    name: f.name || 'photo.jpg',
    type: f.type || 'image/jpeg',
    size: f.size,
    status: 'QUEUED',
    attempts: 0,
    next_attempt_at: null,
    last_error: null,
    work_log_id: null,
    created_at: now,
  }))
  const s = getStore()
  for (const pid of args.removedPhotoIds ?? []) await s.deletePhoto(pid)
  await getEngine().save(log, photos)
  await syncNow(true)
  return (await s.getLog(id)) ?? log
}

export const resendLog = (id: string) => getEngine().resend(id).then(() => syncNow(true))
export const resendPhoto = (id: string) => getEngine().resendPhoto(id).then(() => syncNow(true))
export const dismissLog = (id: string) => getEngine().dismiss(id)

/** Local conflicts the manager has meanwhile resolved on the PC (server state SYNCED) become SYNCED here; their held photos then go up. */
export async function refreshConflictStates(): Promise<void> {
  const owner = currentOwner()
  if (!owner) return
  const s = getStore()
  const api = useAuthStore().api()
  for (const l of await s.listLogs(owner)) {
    if (l.failure_kind !== 'CONFLICT' || !l.work_log_id) continue
    try {
      const r = (await api.get(`/work-logs/${l.work_log_id}`)) as { sync_status?: unknown }
      if (r.sync_status === 'SYNCED') await s.putLog({ ...l, status: 'SYNCED', failure_kind: null, conflict: null, synced_at: Date.now() })
    } catch {
      /* offline or no access any more: the entry stays as it is */
    }
  }
  await syncNow(true)
  await refreshOutbox()
}
