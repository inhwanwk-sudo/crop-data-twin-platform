// @trace FR-WORK-03 FR-WORK-04
// Storage port of the outbox. The engine only sees this interface, so the queue/retry/conflict rules are unit-tested with the in-memory
// implementation (no IndexedDB in the Vitest node environment); `idbStore.ts` is the thin IndexedDB implementation (`idb`).
import type { OutboxLog, OutboxPhoto } from './types'

export interface OutboxStore {
  putLog(log: OutboxLog): Promise<void>
  getLog(id: string): Promise<OutboxLog | undefined>
  listLogs(owner: string): Promise<OutboxLog[]>
  deleteLog(id: string): Promise<void>
  putPhoto(photo: OutboxPhoto): Promise<void>
  getPhoto(id: string): Promise<OutboxPhoto | undefined>
  listPhotos(owner: string): Promise<OutboxPhoto[]>
  listPhotosOfLog(logClientTempId: string): Promise<OutboxPhoto[]>
  deletePhoto(id: string): Promise<void>
  /** Small key-value area: last received lookups (cycles, work codes, plans) and the last used cycle. */
  getCache<T>(key: string): Promise<T | undefined>
  setCache<T>(key: string, value: T): Promise<void>
}

/** In-memory store (tests, and the fallback when IndexedDB is not available: nothing survives a reload then). */
export class MemoryStore implements OutboxStore {
  private logs = new Map<string, OutboxLog>()
  private photos = new Map<string, OutboxPhoto>()
  private cache = new Map<string, unknown>()

  async putLog(log: OutboxLog): Promise<void> {
    this.logs.set(log.client_temp_id, structuredClone(log))
  }
  async getLog(id: string): Promise<OutboxLog | undefined> {
    const v = this.logs.get(id)
    return v ? structuredClone(v) : undefined
  }
  async listLogs(owner: string): Promise<OutboxLog[]> {
    return [...this.logs.values()].filter((l) => l.owner === owner).map((l) => structuredClone(l))
  }
  async deleteLog(id: string): Promise<void> {
    this.logs.delete(id)
  }
  async putPhoto(photo: OutboxPhoto): Promise<void> {
    this.photos.set(photo.photo_id, { ...structuredClone({ ...photo, blob: null }), blob: photo.blob })
  }
  async getPhoto(id: string): Promise<OutboxPhoto | undefined> {
    const v = this.photos.get(id)
    return v ? { ...structuredClone({ ...v, blob: null }), blob: v.blob } : undefined
  }
  async listPhotos(owner: string): Promise<OutboxPhoto[]> {
    return [...this.photos.values()].filter((p) => p.owner === owner).map((p) => ({ ...structuredClone({ ...p, blob: null }), blob: p.blob }))
  }
  async listPhotosOfLog(id: string): Promise<OutboxPhoto[]> {
    return [...this.photos.values()].filter((p) => p.log_client_temp_id === id).map((p) => ({ ...structuredClone({ ...p, blob: null }), blob: p.blob }))
  }
  async deletePhoto(id: string): Promise<void> {
    this.photos.delete(id)
  }
  async getCache<T>(key: string): Promise<T | undefined> {
    const v = this.cache.get(key)
    return v === undefined ? undefined : (structuredClone(v) as T)
  }
  async setCache<T>(key: string, value: T): Promise<void> {
    this.cache.set(key, structuredClone(value))
  }
}
