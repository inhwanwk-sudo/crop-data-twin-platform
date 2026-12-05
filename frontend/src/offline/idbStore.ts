// @trace FR-WORK-03 FR-WORK-04
// IndexedDB implementation of the outbox store (`idb`): database `farm-offline`, stores `outbox_work_log` (client_temp_id),
// `outbox_photo` (Blob) and `cache` (last received lookups). Architecture v1.2 section 8. No token and no money is ever written here.
import { openDB, type DBSchema, type IDBPDatabase } from 'idb'
import type { OutboxStore } from './store'
import type { OutboxLog, OutboxPhoto } from './types'

export const DB_NAME = 'farm-offline'
export const DB_VERSION = 1

interface OfflineDb extends DBSchema {
  outbox_work_log: { key: string; value: OutboxLog; indexes: { by_owner: string } }
  outbox_photo: { key: string; value: OutboxPhoto; indexes: { by_owner: string; by_log: string } }
  cache: { key: string; value: { key: string; value: unknown } }
}

export function isIndexedDbAvailable(): boolean {
  return typeof indexedDB !== 'undefined'
}

export function createIdbStore(name: string = DB_NAME): OutboxStore {
  let opened: Promise<IDBPDatabase<OfflineDb>> | null = null
  const db = () =>
    (opened ??= openDB<OfflineDb>(name, DB_VERSION, {
      upgrade(d) {
        const logs = d.createObjectStore('outbox_work_log', { keyPath: 'client_temp_id' })
        logs.createIndex('by_owner', 'owner')
        const photos = d.createObjectStore('outbox_photo', { keyPath: 'photo_id' })
        photos.createIndex('by_owner', 'owner')
        photos.createIndex('by_log', 'log_client_temp_id')
        d.createObjectStore('cache', { keyPath: 'key' })
      },
    }))
  return {
    putLog: async (log) => void (await (await db()).put('outbox_work_log', log)),
    getLog: async (id) => (await db()).get('outbox_work_log', id),
    listLogs: async (owner) => (await db()).getAllFromIndex('outbox_work_log', 'by_owner', owner),
    deleteLog: async (id) => (await db()).delete('outbox_work_log', id),
    putPhoto: async (p) => void (await (await db()).put('outbox_photo', p)),
    getPhoto: async (id) => (await db()).get('outbox_photo', id),
    listPhotos: async (owner) => (await db()).getAllFromIndex('outbox_photo', 'by_owner', owner),
    listPhotosOfLog: async (id) => (await db()).getAllFromIndex('outbox_photo', 'by_log', id),
    deletePhoto: async (id) => (await db()).delete('outbox_photo', id),
    getCache: async <T>(key: string) => ((await (await db()).get('cache', key))?.value as T | undefined),
    setCache: async <T>(key: string, value: T) => void (await (await db()).put('cache', { key, value })),
  }
}
